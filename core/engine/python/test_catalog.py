"""Worktree declarations and private questions. All tests use disposable roots."""
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import itl_catalog as cli
from itl_inference import Ledger, encode, pin
from itl_workspace import Workspace

COUNT = dict(schema="itl-question/v1", title="Count", operation="overview")
TRACE = dict(COUNT, title="Where?", operation="trace")
PAIRS = dict(schema="itl-inference-study/v1", title="Change?", operation="patterns",
             question=dict(kind="vote", by=["user"], arm="phase", arms=["z", "a"], measure="answer"),
             compare=[["z", "a"]], measures=["answer", "seen"], examples=["B"])


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Parse a fresh namespace per command, but only build the command tree once.
        cls.parser = cli.parser()

    def setUp(self):
        # Only the binding failure test exercises the actual sync boundary.
        self.enterContext(patch("itl_workspace.fsync", lambda fd: None))
        tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, XDG_DATA_HOME=str(tmp / "data")))
        self.ws = Workspace(tmp / "root", tmp / "state/itl/unique")
        self.root = self.ws.itl
        self.root.mkdir(parents=True)
        self.manifest = self.root / "project.toml"
        self.h = Ledger()
        self.h.add("item", "input", "test")
        for phase, answer in (("z", "no"), ("a", "yes")):
            self.h.add(phase, "vote", "test", facts=dict(user="B", phase=phase, answer=answer, seen=True),
                       links=[("from", "item", "data")])
        self.config = 'schema = "itl-project/v1"\n'
        for name in ("two", "one"):
            self.config += f'[projects.{name}]\nfixture="data.jsonl"\nsha256="{self.h.revision}"\n'
            self.put(f"projects/{name}/fixtures/data.jsonl", self.h.export())
            self.put(f"projects/{name}/questions/review.json", encode(PAIRS))
        self.manifest.write_text(self.config)
        self.put("questions/count.json", encode(COUNT))
        self.put("questions/trace.json", encode(TRACE))

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def ask(self, *args):
        return cli.run(self.ws, self.parser.parse_args(args), {"reader": "installed"})

    def test_selective_parsing_keeps_help_and_diagnostics_and_defers_rare_imports(self):
        import itl_inference
        import itl_workspace
        rare = {"subprocess", "tempfile", "TemporaryFile", "tomllib", "difflib", "secrets"}
        for module in (cli, itl_inference, itl_workspace):
            self.assertFalse(rare & set(vars(module)), module.__name__)

        def output(tree, argv):
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit) as exit:
                tree.parse_args(argv)
            return exit.exception.code, out.getvalue(), err.getvalue()

        for width, color in (("30", ""), ("100", "1")):
            with patch.dict(os.environ, COLUMNS=width, FORCE_COLOR=color, NO_COLOR=""):
                full = cli.parser()
                for argv in (("questions", "list", "--help"), ("ask", "--help"), ("init", "--help"),
                             ("questions", "check"), ("questions", "unknown"), ("ask", "--unknown")):
                    self.assertEqual(output(cli.parser(argv), argv), output(full, argv))

    def test_roster_replays_every_case_before_showing_a_group_even_outside_the_checkout(self):
        old = self.h.revision
        for key in ("crew/5", "crew/3", "crew/1", "crew/2", "crew/4", "unrelated"):
            self.h.add(key, "vote", "sheet", facts=dict(user=key, phase="z", answer=True, seen=False))
        data = self.put("projects/one/fixtures/data.jsonl", self.h.export())
        self.manifest.write_text(self.config.replace(old, self.h.revision))
        self.ask("ask", "one/review", "--measure", "seen", "--save", "first")
        path = self.ws.answer("first")
        self.manifest.unlink()
        early = ("questions", "verify", "--file", str(path), "--inventory", str(data), "--pin")
        cmd = (*early, pin(path.read_bytes()))
        table = self.ask(*cmd, "--roster")
        self.assertEqual(table["roster"]["size"], 7)
        self.assertEqual(table["roster"]["total_groups"], 2)
        self.assertEqual(table["answers"][0]["settings"]["question"]["measure"], "seen")
        self.assertEqual(table["roster"]["groups"][0]["readings"][0]["pairs"], [["z", "a", "same"]])
        for n in ("0", "-1", "3"):
            with self.assertRaisesRegex(ValueError, "group from --roster"):
                self.ask(*cmd, "--members", n)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.ask(*cmd, "--roster", "--case", "B")
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(cli.main(self.ws.root, self.ws.journal, {}, [*cmd, "--roster"]), 0)
        self.assertIn("Pair order", out.getvalue())
        self.assertIn("--members N", out.getvalue())
        self.assertNotIn("unrelated", out.getvalue())
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(cli.main(self.ws.root, self.ws.journal, {}, [*cmd, "--members", "2"]), 0)
        self.assertIn("unrelated", out.getvalue())
        focus = self.ask(*cmd, "--members", "1", "--show", "--json")
        self.assertEqual(focus["roster"]["groups"], table["roster"]["groups"][:1])
        self.assertNotIn("unrelated", json.dumps(focus))
        bad = json.loads(path.read_bytes())
        bad["report"]["results"][0]["cases"]["unrelated"]["z"].clear()
        path.write_bytes(encode(bad) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*early, pin(path.read_bytes()), "--members", "1")

    def test_grouped_challenge_keeps_withdrawal_and_saves_every_case_including_conflicts(self):
        from itl_support import Projection
        p = Projection()
        for key, value in (("a", True), ("b", 1), ("c", "hidden")):
            p.evidence(key, "sheet", value, origin=key)
        p.case("conflict", "plan", {"votes": ["a", "b"]})
        p.case("working", "plan", {"votes": ["a", "c"]})
        self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="votes",
                    title="Agree?", examples=["conflict"], assumptions="Require two.",
                    rule=dict(type="agreement", minimum=2))
        self.put("projects/one/questions/agree.json", encode(spec))
        self.ask("ask", "one/agree", "--without", "c", "--withdraw-each", "--save", "strict")
        with redirect_stdout(StringIO()):
            self.ask("questions", "copy", "one/agree", "one")
        self.ws.draft("one/agree", "one").write_bytes(encode(dict(spec, rule=dict(type="agreement", minimum=1))))
        cmd = ("questions", "challenge", "strict")
        with self.assertRaisesRegex(ValueError, "with --with or --draft"):
            self.ask(*cmd, "--template", "--roster")
        cmd += ("--draft", "one/agree", "one", "--save", "another")
        with self.assertRaisesRegex(ValueError, "group from --roster"):
            self.ask(*cmd, "--members", "3")
        self.assertFalse(self.ws.answer("another").exists())
        group = self.ask(*cmd, "--members", "2")
        self.assertNotIn("hidden", str(group))
        self.assertNotIn("conflict", str(group))
        self.assertEqual(group["roster"]["groups"][0]["readings"], [
            dict(state="unresolved", reason="1 independent source, need 2"), dict(state="determined", value=True)])
        self.assertTrue(group["answers"][1]["sweep"])
        self.assertEqual(group["answers"][1]["withheld_count"], 1)
        with redirect_stdout(StringIO()) as out:
            cli.show(group)
        for part in ("full answer", "assumptions are unchanged", "Starting view", "determined true",
                     "records withheld 1", "itl questions compare strict another --case ID"):
            self.assertIn(part, out.getvalue())
        compare = ("questions", "compare", "strict", "another")
        self.assertEqual(group["roster"], self.ask(*compare, "--members", "2")["roster"])
        first, second = self.ask(*compare, "--roster")["roster"]["groups"]
        self.assertEqual(first["ids"], ["conflict"])
        self.assertEqual(second["ids"], ["working"])
        for option in ("--cross", "--upstream", "--withdraw-each"):
            with self.assertRaisesRegex(ValueError, "two saved views"):
                self.ask(*compare, "--roster", option)

    def test_export_copies_the_checked_bytes_once_after_replay(self):
        saved = self.ask("ask", "one/review", "--measure", "seen", "--save", "early")
        raw = self.ws.answer("early").read_bytes()
        source = self.root / "projects/one/fixtures/data.jsonl"
        self.manifest.unlink()
        target = self.ws.root.parent / "review shelf/answer.json"
        verify = ("questions", "verify", "early", "--inventory", str(source), "--pin", saved["saved"]["sha256"])
        argv = (*verify, "--export", str(target))
        args = cli.parser(argv).parse_args(argv)  # as main does: the one command, not the whole tree
        self.assertEqual(vars(args), vars(self.parser.parse_args(argv)))
        # A replacement at the old path during replay must never enter the copy.
        calculate = cli.calculate

        def replace(*a, **kw):
            self.ws.answer("early").write_bytes(b"new bytes")
            return calculate(*a, **kw)

        with patch.object(cli, "calculate", side_effect=replace):
            checked = cli.run(self.ws, args, {"reader": "new"})
        self.assertFalse(checked["same_implementation"])
        self.assertEqual(checked["exported"], dict(bytes=len(raw), withdrawal=False))
        self.assertEqual(checked["revision"], self.h.revision)
        self.assertEqual(checked["sha256"], pin(raw))
        self.assertEqual([target], list(target.parent.iterdir()))
        self.assertEqual(target.stat().st_mode & 0o077, 0)
        self.assertEqual(target.read_bytes(), raw)
        received = ("questions", "verify", "--file", str(target), *verify[3:])
        self.assertTrue(self.ask(*received)["same_implementation"])
        with redirect_stdout(StringIO()) as text:
            self.assertEqual(cli.main(self.ws.root, self.ws.journal, {}, received), 0)
        self.assertIn("--case ID", text.getvalue())
        self.assertNotIn("--export FILE", text.getvalue())
        with self.assertRaisesRegex(ValueError, "private saved answer"):
            self.ask(*received, "--export", str(target.parent / "second"))
        self.assertEqual([target], list(target.parent.iterdir()))

    def test_export_requires_both_checks_and_a_fresh_external_destination(self):
        self.ask("ask", "one/review", "--save", "early")
        target = self.ws.root.parent / "copy.json"
        verify = ("questions", "verify", "early", "--export")
        with self.assertRaisesRegex(ValueError, "outside the worktree"):
            self.ask(*verify, str(self.ws.root / "oops"))
        with self.assertRaisesRegex(ValueError, "answer pin mismatch"):
            self.ask(*verify, str(target), "--pin", "0" * 64)
        wrong = self.put("other.jsonl", Ledger().export())
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*verify, str(target), "--inventory", str(wrong))
        self.assertFalse(target.exists())
        target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.ask(*verify, str(target))
        self.assertEqual(target.read_bytes(), b"keep")
        link = target.parent / "link"
        link.symlink_to(self.ws.root, target_is_directory=True)
        with self.assertRaises(OSError):
            self.ask(*verify, str(link / "oops"))
        self.assertFalse((self.ws.root / "oops").exists())
        path = self.ws.answer("early")
        packet = json.loads(path.read_bytes())
        packet["report"]["results"][0]["pairs"][0]["changed"] += 1
        path.write_bytes(encode(packet) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*verify, str(target.parent / "bad"), "--pin", pin(path.read_bytes()))
        self.assertFalse((target.parent / "bad").exists())

    def test_verify_case_checks_the_full_answer_then_shows_both_measures_with_sources(self):
        old = self.h.revision
        self.h.add("other", "vote", "unrelated", facts=dict(user="unrelated", phase="z", answer=False, seen=None))
        source = self.put("projects/one/fixtures/data.jsonl", self.h.export())
        self.manifest.write_text(self.config.replace(old, self.h.revision))
        saved = self.ask("ask", "one/review", "--measure", "seen", "--source", "item", "--save", "early")
        packet = self.ws.root.parent / "copy.json"
        verify = ("questions", "verify")
        checked = self.ask(*verify, "early", "--export", str(packet))
        self.manifest.unlink()
        received = ("--file", str(packet), "--inventory", str(source))
        flags = (*received, "--pin", saved["saved"]["sha256"])
        with self.assertRaisesRegex(ValueError, "verify --file ANSWER --pin SHA256 --inventory FILE --case=B"):
            self.ask("questions", "where", "B", *flags)
        with self.assertRaisesRegex(ValueError, "record ID"):
            self.ask(*verify, *flags, "--case", "item")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            cli.parser(verify).parse_args([*verify, "early", "--case", "B", "--export", str(packet)])
        result = self.ask(*verify, *flags, "--case", "B", "--show")
        self.assertEqual(result["verification"]["result_sha256"], checked["result_sha256"])
        self.assertTrue(result["verification"]["pinned"])
        self.assertNotIn("unrelated", json.dumps(result))
        reading = result["readings"]["B"]
        self.assertEqual(reading["sources"], {"a": "test", "z": "test"})
        self.assertEqual(reading["pairs"][0]["state"], "same")
        self.assertEqual(reading["default"]["pairs"][0]["state"], "changed")
        self.assertEqual(reading["paths"]["records"][0]["paths"]["path"][0]["link"][1], "item")
        with redirect_stdout(StringIO()) as text:
            cli.show(result)
        for part in ("seen · overrides answer", "Default measure", "z vs a · same", "z vs a · changed"):
            self.assertIn(part, text.getvalue())
        forged = json.loads(packet.read_bytes())
        forged["report"]["results"][0]["cases"]["unrelated"]["z"].clear()
        packet.write_bytes(encode(forged) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*verify, *received, "--pin", pin(packet.read_bytes()), "--case", "B")

    def test_ask_starts_a_separate_study_from_the_input_behind_a_received_trace(self):
        data = self.put("projects/one/fixtures/votes.jsonl", self.h.export())
        self.manifest.write_text(self.config + f'[projects.one.inputs.archive]\nfixture="votes.jsonl"\nsha256="{self.h.revision}"\n')
        direct = self.ask("ask", "one/review", "--input", "archive")["results"][0]
        first = self.ask("ask", "global/trace", "--project", "one", "--input", "archive",
                         "--id", "z", "--against", "a", "--save", "first")
        for options in ([], ["--show"]):
            with redirect_stdout(StringIO()) as text:
                self.assertEqual(cli.main(self.ws.root, self.ws.journal, {}, ["questions", "verify", "first", *options]), 0)
            self.assertNotIn("--case", text.getvalue())
            self.assertNotIn("questions where", text.getvalue())
            self.assertIn("questions fields --answer first", text.getvalue())
        packet = self.ws.answer("first")
        data = data.rename(self.root.parent / "original.jsonl")
        self.manifest.write_text(self.config)
        args = ("--file", str(packet), "--inventory", str(data))
        pinned = (*args, "--pin", first["saved"]["sha256"])
        with self.assertRaisesRegex(ValueError, "--pin"):
            self.ask("ask", "one/review", *args)
        with self.assertRaisesRegex(ValueError, "mismatched"):
            self.ask("ask", "two/review", *pinned)
        for option in ("--input", "--at"):
            with self.assertRaisesRegex(ValueError, "fixes the input"):
                self.ask("ask", "one/review", *pinned, option, "other")
        with self.assertRaisesRegex(ValueError, "--answer"):
            self.ask("ask", "one/review", "--inventory", str(data))
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask("ask", "one/review", *args, "--pin", "0" * 64, "--save", "wrong")
        draft = self.ask("questions", "fields", *pinned, "--template", "vote", "answer",
                         "--by", "user", "--pair", "phase", "z", "a", "--draft", "global/votes", "trial")
        with patch.object(cli, "project_inventory", side_effect=AssertionError):
            result = self.ask("ask", "global/votes", "--draft", "trial", *pinned, "--save", "fresh")
            maintained = self.ask("ask", "one/review", "--answer", "first", "--inventory", str(data))
        self.assertEqual(maintained["results"][0]["result_sha256"], direct["result_sha256"])
        row, = result["results"]
        self.assertEqual(row["input"], "archive")
        self.assertEqual(row["pairs"], direct["pairs"])
        self.assertEqual(row["arguments"], dict(measure="answer"))
        self.assertNotIn("comparison", result)
        with redirect_stdout(StringIO()) as text:
            cli.show(draft)
            cli.show(result)
        self.assertIn("ask global/votes --draft trial --file ANSWER --pin SHA256 --inventory FILE", text.getvalue())
        self.assertIn("verify fresh --inventory FILE", text.getvalue())
        forged = json.loads(packet.read_bytes())
        forged["report"]["results"][0]["path"] = []
        packet.write_bytes(encode(forged) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask("ask", "one/review", *args, "--pin", pin(packet.read_bytes()), "--save", "wrong")
        self.assertFalse(self.ws.answer("wrong").exists())
        packet.unlink()
        self.manifest.unlink()
        verified = self.ask("questions", "verify", "fresh", "--inventory", str(data), "--show")
        self.assertEqual(verified["verification"]["inventory_answer_sha256"], first["saved"]["sha256"])
        self.assertEqual(verified["report"]["results"], result["results"])
        self.assertNotIn("input_answer", verified["report"])
        self.assertNotIn(str(data), self.ws.answer("fresh").read_text())

    def test_fields_replay_the_supplied_inventory_before_inspecting_or_writing(self):
        saved = self.ask("ask", "one/review", "--save", "old")
        packet = self.ws.answer("old")
        path = self.root / "projects/one/fixtures/data.jsonl"
        private = ("questions", "fields", "--answer", "old")
        received = ("questions", "fields", "--file", str(packet), "--inventory", str(path))
        pinned = (*received, "--pin", saved["saved"]["sha256"])
        self.manifest.unlink()
        with self.assertRaisesRegex(ValueError, "pin"):
            self.ask(*received)
        for flags in (("--at", "new"), ("--input", "other")):
            with self.assertRaisesRegex(ValueError, "fixes the input"):
                self.ask(*pinned, *flags)
        with self.assertRaisesRegex(ValueError, "--answer"):
            self.ask("questions", "fields", "--project", "one", "--inventory", str(path))
        spec = ("--template", "vote", "seen", "--by", "user", "--pair", "phase", "z", "a")
        with patch.object(cli, "settings", side_effect=AssertionError):
            listing = self.ask(*pinned)
            self.assertTrue(listing["scope"]["answer"]["verified"]["pinned"])
            self.assertEqual(listing["fields"]["vote"]["records"], 2)
            detail = self.ask(*private, "--inventory", str(path), "--id", "z")
            self.assertEqual(detail["detail"]["sources"]["item"]["source"], "test")
            values = self.ask(*pinned, "--values", "vote", "phase", "--where", "answer", '"no"')
            self.assertEqual(values["discovery"]["values"], [dict(value="z", count=1, first="z")])
            with redirect_stdout(StringIO()) as text, redirect_stderr(StringIO()) as hint:
                self.ask(*pinned, *spec)
            self.assertEqual(json.loads(text.getvalue())["question"]["measure"], "seen")
            self.assertIn("--with QUESTION.json", hint.getvalue())
        self.manifest.write_text(self.config.replace(self.h.revision, "0" * 64) +
                                 '[projects.one.field_notes.vote]\nphase="current label"\n')
        with self.assertRaisesRegex(ValueError, "pin changed"):
            self.ask(*private)
        with self.assertRaisesRegex(ValueError, "SCOPE/NAME"):
            self.ask(*pinned, *spec, "--draft", "new", "trial")
        with self.assertRaisesRegex(ValueError, "mismatched"):
            self.ask(*pinned, *spec, "--draft", "two/new", "trial")
        draft = ("--draft", "one/new", "trial")
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*received, "--pin", "0" * 64, *spec, *draft)
        path.write_bytes(Ledger().export())
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*pinned, *spec, *draft)
        path.write_bytes(self.h.export())
        self.assertFalse(self.ws.draft("one/new", "trial").exists())
        result = self.ask(*pinned, *spec, *draft)
        with redirect_stdout(StringIO()) as text:
            for report in (self.ask(*pinned), detail, values, result):
                cli.show(report)
        self.assertNotIn("current label", text.getvalue())
        self.assertIn("itl questions inspect --project one", text.getvalue())
        self.assertIn(self.h.revision, text.getvalue())
        inspected = self.ask("questions", "inspect", "--project", "one")
        self.assertEqual(inspected["inputs"]["one"]["expected"], "0" * 64)
        self.assertEqual(inspected["inputs"]["one"]["field_notes"]["vote"]["phase"], "current label")
        self.assertIn("link[0]", text.getvalue())
        self.assertIn("challenge --file ANSWER --pin SHA256 --inventory FILE --draft one/new trial", text.getvalue())
        trial = self.ask("questions", "challenge", *pinned[2:], *draft, "--save", "edited")
        self.assertEqual(trial["comparison"]["pairs"][0]["became_equal"], ["B"])
        self.assertEqual(self.ask(*private, "--inventory", str(path))["fields"], listing["fields"])
        forged = json.loads(packet.read_bytes())
        forged["report"]["results"][0]["cases"]["B"]["a"][0]["value"] = False
        packet.write_bytes(encode(forged) + b"\n")
        with patch.object(cli, "record_fields", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "differs from replay"):
                self.ask(*received, "--pin", pin(packet.read_bytes()), "--id", "a")

    def test_fields_on_a_withdrawal_offer_only_visible_plans_even_across_groups(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("a", "hidden page", "secret", origin="absent")
        p.evidence("b", "kept page", "yes", origin="here")
        p.evidence("gap", "hidden source", gap="blank", origin="absent")
        p.case("panel", "plan", {"votes": ["a", "b"], "all": ["a", "gap", "b"]}, answer="secret")
        self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        self.ask("questions", "fields", "--project", "one", "--support", "votes", "--complete",
                 "--draft", "first", "trial")
        start = self.ask("ask", "one/first", "--draft", "trial", "--without-origin", "absent",
                         "--withdraw-each", "--save", "held")
        checked = self.ask("questions", "verify", "held", "--case", "panel")
        self.assertTrue(checked["sweep"])
        self.assertEqual(checked["withheld_count"], 2)
        self.assertEqual(checked["readings"]["panel"]["case"]["gaps"], {"a": "withheld"})
        packet = self.ws.root.parent / "review.json"
        with redirect_stdout(StringIO()) as text:
            cli.show(self.ask("questions", "verify", "held", "--export", str(packet)))
            cli.show(checked)
        for part in ("intact inventory", "can inspect withheld values", "Starting view", "kept page"):
            self.assertIn(part, text.getvalue())
        for part in ("hidden page", "secret", "hidden source"):
            self.assertNotIn(part, text.getvalue() + json.dumps(checked) + packet.read_text())
        cmd = ("questions", "fields", "--answer", "held")
        for args in (("--id", "panel"), ("--id", "a"), ("--values", "evidence", "value"),
                     ("--template", "case", "answer", "--expect", "true")):
            with self.assertRaisesRegex(ValueError, "--support"):
                self.ask(*cmd, *args)
        with patch.object(Ledger, "watch_requirements", autospec=True, side_effect=Ledger.watch_requirements) as scan:
            same = self.ask(*cmd, "--support", "votes")
            self.assertEqual(scan.call_count, 1)
        listing = self.ask(*cmd)
        self.assertEqual(set(listing["fields"]), {"case"})
        group = (*cmd, "--support", "all")
        profile = self.ask(*group)
        self.assertEqual(profile["support"]["withheld"], 2)
        self.assertEqual(profile["support"]["values"], [dict(value="yes", count=1, first="b", case="panel")])
        draft = self.ask(*group, "--threshold", "2", "yes", "no", "--draft", "one/new", "trial")
        with redirect_stdout(StringIO()) as text:
            for report in (listing, same, profile, draft):
                cli.show(report)
                print(json.dumps(report))
        for hidden in ("hidden page", "hidden source", "secret", "blank"):
            self.assertNotIn(hidden, text.getvalue())
        self.assertIn("starting view", text.getvalue())
        self.assertIn("2 distinct required IDs withheld", text.getvalue())
        self.assertEqual(draft["support"]["unrecognized"], 0)
        challenge = self.ask("questions", "challenge", "held", "--draft", "one/new", "trial")
        self.assertEqual(challenge["proposal"]["view_sha256"], start["results"][0]["view_sha256"])
        ask = ("ask", "one/new", "--draft", "trial", "--answer", "held")
        with self.assertRaisesRegex(ValueError, "withholds evidence"):
            self.ask("ask", "global/trace", "--answer", "held", "--id", "panel")
        with self.assertRaisesRegex(ValueError, "withdrawal is fixed"):
            self.ask(*ask, "--without", "b")
        trial = self.ask(*ask, "--save", "separate")
        row, = trial["results"]
        self.assertEqual(row["view"], start["results"][0]["view"])
        self.assertEqual(row["arguments"], dict(without_origin=["absent"]))
        self.assertNotIn("impact", row)
        self.assertNotIn("secret", json.dumps(trial))
        self.assertEqual(self.ask(*ask, "--withdraw-each")["results"][0]["impact"], challenge["proposal"]["impact"])
        self.ask("questions", "verify", "separate")

    def test_upstream_replays_both_studies_before_tracing_the_focused_case(self):
        old = Ledger()
        old.add("ancestor", "source", "receipt", mode="opaque")
        old.add("item", "input", "test", links=[("from", "ancestor", "receipt")])
        for row in list(self.h.rows())[1:]:
            old.add(**row)
        path = self.put("projects/one/fixtures/earlier.jsonl", old.export())
        self.manifest.write_text(self.config + f'[projects.one.inputs.earlier]\nfixture="earlier.jsonl"\nsha256="{old.revision}"\n')
        first = self.ask("ask", "one/review", "--input", "earlier", "--save", "old")
        second = self.ask("ask", "one/review", "--save", "new")
        cmd = ("questions", "compare", "old", "new")
        plain = self.ask(*cmd, "--case", "B")
        self.assertFalse(plain["comparison"]["details"])
        self.assertNotIn("upstream", plain["case"])
        scan = self.ask(*cmd, "--upstream")
        self.assertEqual(scan["upstream"]["changed"], {"B": dict(record="item", distance=1)})
        summary = cli.focused_upstream(scan)
        self.assertEqual(summary["upstream"]["stops"],
                         dict(before=dict(gap=[], opaque=["B"]), after=dict(gap=[], opaque=[])))
        self.assertNotIn("ancestor", str(summary["upstream"]))
        compact = summary["comparison"]
        self.assertNotIn("details", compact)
        self.assertEqual(compact["pairs"][0]["before"], dict(changed=1, same=0, unresolved=0))
        args = ("--case", "B", "--upstream")
        result = self.ask(*cmd, *args)
        delta = result["case"]["upstream"]
        focused = cli.focused_upstream(result)
        self.assertNotIn("details", focused["comparison"])
        self.assertEqual(focused["case"], result["case"])
        self.assertEqual(delta["before"]["targets"], ["z", "a"])
        self.assertEqual(delta["left"], {"ancestor": "absent"})
        self.assertEqual(delta["changed"]["item"]["links"][1], [])
        with redirect_stdout(StringIO()) as output:
            cli.show(plain)
            cli.show(scan)
            cli.show(result)
            cli.show(self.ask("questions", "private"))
        for text in ("--upstream", "--case=B", "nearest changed record item", "before opaque 1 · try --case=B",
                     "after opaque 0", "omitted inputs",
                     "ancestor → item → z", "link 0", "No longer reached 1"):
            self.assertIn(text, output.getvalue())
        for flags in (("--upstream", "--withdraw-each"), ("--upstream", "--id", "A"), (*args, "--cross"),
                      ("--values-for", "item"), ("--upstream", "--values-for", "item")):
            with self.assertRaisesRegex(ValueError, "--upstream"):
                self.ask(*cmd, *flags)
        with self.assertRaisesRegex(ValueError, "--case='chair/pitch 12'"):
            cli.check_case_id("12", "unknown", dict(cases={}, roster=["chair/pitch 12"]))
        self.manifest.unlink()
        received = ("questions", "compare", "--upstream", "--left-file", str(self.ws.answer("old")),
                    "--left-pin", first["saved"]["sha256"], "--left-inventory", str(path),
                    "--right-file", str(self.ws.answer("new")), "--right-pin", second["saved"]["sha256"],
                    "--right-inventory", str(self.root / "projects/one/fixtures/data.jsonl"))
        self.assertEqual(self.ask(*received, "--case", "B")["case"], result["case"])
        self.assertEqual(self.ask(*received)["upstream"], scan["upstream"])
        path.write_bytes(self.h.export())
        with patch.object(Ledger, "compare_upstream", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                self.ask(*received, "--case", "B")
        with patch.object(Ledger, "scan_upstream", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                self.ask(*received)

    def test_requested_cases_share_verified_answers_and_keep_only_their_own_evidence(self):
        special = "-a,b / 東京"
        spec = dict(PAIRS, examples=["unrequested"])
        self.put("projects/one/questions/review.json", encode(spec))
        sides = []
        for label in ("before", "after"):
            h = Ledger()
            h.add("cut", "input", "receipt", mode="gap", gaps={"value": "pending"})
            h.add("mid", "input", "trace", facts={"v": label}, links=[("uses", "cut", "prior")])
            for key in ("same", "change", special, label, "unrequested"):
                for arm in ("z", "a"):
                    if key == special and arm == "a":
                        continue
                    source = label if key == "same" else "line " + key
                    facts = dict(user=key, phase=arm, answer=key, seen=True)
                    links = [("from", "mid", "basis")] if key == "change" else []
                    h.add(key + arm, "vote", source, facts=facts, links=links)
            inventory = self.put(f"projects/one/fixtures/{label}.jsonl", h.export())
            self.manifest.write_text(self.config.replace("data.jsonl", inventory.name)
                                     .replace(self.h.revision, h.revision))
            saved = self.ask("ask", "one/review", "--measure", "seen", "--save", label)
            sides.append((str(self.ws.answer(label)), saved["saved"]["sha256"], str(inventory)))
        self.manifest.unlink()
        (first, digest, original), (last, other, current) = sides
        verify = ("questions", "verify", "--file", first, "--pin", digest, "--inventory", original)
        compare = ("questions", "compare", "--left-file", first, "--left-pin", digest, "--left-inventory", original,
                   "--right-file", last, "--right-pin", other, "--right-inventory", current)
        ids = [special, "missing", "same", "change", "before", "after"]
        flags = ["--case-id=" + k for k in ids + ["same"]]
        for cmd, replays in ((verify, 1), (compare, 2), ((*compare, "--upstream"), 2)):
            with patch.object(cli, "replay", wraps=cli.replay) as checked:
                batch = self.ask(*cmd, *flags)
                self.assertEqual(checked.call_count, replays)
            self.assertEqual(list(batch["readings"]), ids)
            self.assertNotIn("unrequested", str(batch))
            with redirect_stdout(StringIO()) as out:
                cli.show(batch)
            self.assertNotIn("unrequested", out.getvalue())
            self.assertIn("missing · unavailable", out.getvalue())
            self.assertEqual(batch["unavailable"], ["missing", "after"] if cmd == verify else ["missing"])
            for key, item in batch["readings"].items():
                if key in batch["unavailable"]:
                    self.assertIsNone(item)
                    continue
                single = self.ask(*cmd, "--case=" + key)
                if cmd == verify:
                    self.assertEqual(item, single["readings"][key])
                else:
                    self.assertEqual({k: v for k, v in item.items() if k != "evidence"}, single["case"])
                    for side, answer in zip(("before", "after"), single["answers"]):
                        self.assertEqual(item["evidence"][side].get("sources"), answer.get("sources"))
        self.assertEqual(batch["readings"]["change"]["upstream"]["after"]["stops"], {"cut": "gap"})
        self.assertEqual(batch["readings"]["same"]["upstream"]["citation_only"], ["samez", "samea"])
        self.assertIsNone(batch["readings"]["before"]["after"])
        self.assertIsNone(batch["readings"]["after"]["before"])
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*compare, "--right-pin", digest, *flags)
        with self.assertRaisesRegex(ValueError, "32"):
            self.ask(*verify, *(["--case-id=same"] * 33))
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.ask(*verify, *flags, "--export", "never")

    def test_upstream_uses_only_this_group_and_respects_each_withdrawal(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("a", "unseen citation", "never display", origin="lost")
        p.ledger.add("b", "evidence", "leaf", facts=dict(value="no"), links=[("uses", "a", "hidden link")])
        p.evidence("c", "blank", gap="unreadable")
        p.evidence("other", "other group", "no")
        p.case("panel", "plan", {"votes": ["a", "b", "c", "d"], "other": ["other"]})
        self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="votes",
                    title="Who?", examples=[], assumptions="All", rule=dict(type="all"))
        self.put("projects/one/questions/votes.json", encode(spec))
        self.ask("ask", "one/votes", "--without-origin", "lost", "--save", "first")
        self.ask("ask", "one/votes", "--without", "a", "--without", "b", "--save", "next")
        result = self.ask("questions", "compare", "first", "next", "--case", "panel", "--upstream")
        delta = result["case"]["upstream"]
        self.assertEqual(delta["before"]["targets"], ["b", "c"])
        self.assertEqual(delta["after"]["targets"], ["c"])
        self.assertEqual(delta["after"]["stops"], {"c": "gap"})
        self.assertEqual(delta["left"], {"b": "withheld"})
        batch = self.ask("questions", "compare", "first", "next", "--case-id", "panel", "--upstream")
        self.assertEqual(batch["readings"]["panel"]["upstream"], delta)
        for side, answer in zip(("before", "after"), result["answers"]):
            evidence = batch["readings"]["panel"]["evidence"][side]
            self.assertEqual(evidence["citations"], answer["citations"])
            self.assertEqual(evidence["gap_sources"], answer["gap_sources"])
        self.assertEqual(self.ask("questions", "verify", "first", "--case-id", "panel")["readings"],
                         self.ask("questions", "verify", "first", "--case", "panel")["readings"])
        scan = self.ask("questions", "compare", "first", "next", "--upstream")
        self.assertEqual(scan["upstream"]["different_targets"], ["panel"])
        self.assertEqual(scan["upstream"]["stops"],
                         {side: dict(gap=["panel"], opaque=[]) for side in ("before", "after")})
        self.assertEqual(scan["upstream"]["target_changes"]["panel"],
                         dict(added=0, removed=1, shared=1, reordered=False, citation_only=False))
        # The separate reading comparison below the scan describes existing
        # visible gap reasons. The upstream summary adds only case membership.
        with redirect_stdout(StringIO()) as summary:
            cli.show_scan(scan["upstream"])
        self.assertNotIn("unreadable", summary.getvalue())
        self.assertIn("after gap 1 · try --case=panel", summary.getvalue())
        with redirect_stdout(StringIO()) as text:
            cli.show(scan)
            cli.show(result)
        self.assertIn("Removed starting records · case count 1 · try --case=panel", text.getvalue())
        self.assertIn("Cases retaining at least one starting ID 1 · changes on those paths 0", text.getvalue())
        self.assertIn("Removed starting records 1 · b", text.getvalue())
        for item in ("a", "b", "other"):
            with self.assertRaisesRegex(ValueError, "reached on both"):
                self.ask("questions", "compare", "first", "next", "--case", "panel", "--upstream", "--values-for", item)
        for phrase in ("unseen citation", "never display", "other group", "hidden link"):
            self.assertNotIn(phrase, str(result))
            self.assertNotIn(phrase, str(scan))
            self.assertNotIn(phrase, str(batch))

    def test_check_proposal_carries_a_pinned_example_without_writing_or_importing_state(self):
        name = "one/review"
        with redirect_stdout(StringIO()) as text, redirect_stderr(StringIO()) as hint:
            self.ask("questions", "copy", name, "private")
            self.ask("questions", "diff", name, "private", "--as", "test", "--check", "B")
        raw = text.getvalue().split("\n", 1)[1]
        self.assertIn('git -C "$(git rev-parse --show-toplevel)" apply --check', hint.getvalue())
        self.assertNotIn("git -C", raw)
        self.assertIn("+++ b/.itl/projects/one/questions/test.json", raw)
        self.assertIn("+++ b/.itl/projects/one/checks/test.json", raw)
        self.assertNotIn("private", raw)
        self.assertFalse((self.root / "projects/one/checks").exists())
        data = "\n".join(line[1:] for line in raw.rsplit("@@\n", 1)[-1].splitlines())
        proposal = json.loads(data)
        self.assertEqual(proposal["question"], "one/test")
        self.assertEqual(proposal["examples"]["inventory_sha256"], self.h.revision)
        self.put("projects/one/questions/test.json", encode(PAIRS))
        path = self.put("projects/one/checks/test.json", data.encode())
        cmd = ("questions", "check", "one/test")
        result = self.ask(*cmd)
        self.assertEqual(result["results"][0]["actual"]["pairs"], [["z", "a", "changed"]])
        self.assertEqual(result["examples_sha256"], pin(path.read_bytes()))
        # Only text paths follow the caller. The example and answer
        # metadata keep their root-relative spelling across directories.
        nested = self.ws.root / "work" / "two words"
        nested.mkdir(parents=True)
        outputs = []
        for cwd in (self.ws.root, nested):
            with chdir(cwd), redirect_stdout(StringIO()) as text:
                cli.show(result, root=self.ws.root)
            shown = text.getvalue().splitlines()[0].split(" · ")[-1]
            self.assertEqual((cwd / shown).resolve(), path)
            with chdir(cwd), redirect_stdout(StringIO()) as encoded:
                self.assertEqual(cli.main(self.ws.root, self.ws.journal, {}, [*cmd, "--json"]), 0)
            outputs.append(encoded.getvalue())
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(result["example_file"], ".itl/projects/one/checks/test.json")
        with redirect_stdout(StringIO()) as text:
            self.ask("questions", "copy", "one/test", "another")
            cli.show(result)
        draft = self.ws.draft("one/test", "another")
        draft.write_bytes(encode(dict(PAIRS, question=dict(PAIRS["question"], measure="seen"))))
        with redirect_stdout(StringIO()) as text:
            self.assertEqual(cli.main(self.ws.root, self.ws.journal, {}, [*cmd, "--draft", "another"]), 1)
        self.assertIn("mismatch", text.getvalue())
        self.assertIn("same", text.getvalue())
        self.assertEqual(self.ask(*cmd), result)
        path.write_bytes(b'{"invalid":true}')
        with patch.object(cli, "inventory", side_effect=AssertionError):
            for action in ("list", "inspect"):
                with redirect_stdout(StringIO()) as text:
                    cli.show(self.ask("questions", action), root=self.ws.root)
                self.assertIn("itl questions check one/test", text.getvalue())
            with self.assertRaisesRegex(ValueError, "expected example"):
                self.ask(*cmd)
        self.assertEqual(self.ask("ask", "one/test")["results"][0]["status"], "ok")
        path.unlink()
        path.symlink_to(self.manifest)
        with self.assertRaises(OSError):
            self.ask(*cmd)

    def test_global_checks_resolve_defaults_and_never_open_private_bindings(self):
        from itl_questions import case_examples
        spec = json.loads(encode(PAIRS))
        del spec["question"]["measure"]
        self.put("questions/review.json", encode(spec))
        self.manifest.write_text(self.config + '[projects.one.defaults]\nmeasure="seen"\n'
                                 '[projects.one.inputs.private]\nsource="restricted"\n')
        check = dict(question="global/review", project="one", input="default",
                     examples=case_examples(self.h, PAIRS, ["B"]))
        path = self.put("projects/one/checks/global/review.json", encode(check))
        cmd = ("questions", "check", "global/review")
        with self.assertRaisesRegex(ValueError, "choose --project"):
            self.ask(*cmd)
        with self.assertRaisesRegex(ValueError, "no examples"):
            self.ask(*cmd, "--project", "two")
        row, = self.ask(*cmd, "--project", "one")["results"]
        self.assertEqual(row["status"], "mismatch")
        self.assertEqual(row["actual"]["pairs"], [["z", "a", "same"]])
        path.write_bytes(encode(dict(check, input="private")))
        with redirect_stdout(StringIO()):
            self.ask("questions", "copy", "global/review", "d")
        diff = ("questions", "diff", "global/review", "d", "--project", "one", "--check", "B")
        with patch.object(Workspace, "source", side_effect=AssertionError), redirect_stdout(StringIO()) as text:
            for args in [(*cmd, "--project", "one"), (*diff, "--input", "private")]:
                with self.assertRaisesRegex(ValueError, "pinned fixture"):
                    self.ask(*args)
            self.assertEqual(text.getvalue(), "")
        with redirect_stdout(StringIO()) as text, redirect_stderr(StringIO()):
            self.ask(*diff)
        self.assertIn("+++ b/.itl/projects/one/checks/global/review.json", text.getvalue())
        with redirect_stdout(StringIO()) as text, self.assertRaisesRegex(ValueError, "outside the roster"):
            self.ask(*diff, "--as", "alternative", "--check", "absent")
        self.assertEqual(text.getvalue(), "")

    def test_private_names_survive_missing_catalog_and_isolate_unreadable_neighbors(self):
        private = ("questions", "private")
        self.assertFalse(self.ask(*private)["answers"])
        self.assertFalse(self.ws.journal.parent.exists())
        with redirect_stdout(StringIO()):
            self.ask("questions", "copy", "one/review", "old")
        question = self.ws.draft("one/review", "old")
        self.ask("ask", "one/review", "--draft", "old", "--save", "before", "--measure", "seen")
        question.write_bytes(encode(dict(PAIRS, title="Revised")))
        self.ask("ask", "one/review", "--draft", "old", "--save", "now")
        os.utime(self.ws.answer("before"), (1, 1))
        with patch.object(cli, "read", wraps=cli.read) as reader:
            recent = self.ask(*private, "--recent", "1")
            self.assertEqual([x["name"] for x in recent["answers"]], ["now"])
            self.assertEqual(recent["omitted"], 1)
            self.assertEqual([c.args[0] for c in reader.call_args_list], [question, self.ws.answer("now")])
        with self.assertRaisesRegex(ValueError, "positive"):
            self.ask(*private, "--recent", "0")
        self.ws.answer("other").symlink_to(self.ws.answer("before"))
        malformed = json.loads(self.ws.answer("before").read_bytes())
        malformed["report"]["question"] = "wrong/scope/name"
        cli.write(self.ws.answer("bad"), encode(malformed))
        cli.write(self.ws.answer("broad"), self.ws.answer("before").read_bytes())
        self.ws.answer("broad").chmod(0o644)
        (self.ws.private("work") / "alias").symlink_to(question.parents[1])
        with patch.object(Workspace, "private_files", side_effect=AssertionError):
            for action in ("list", "inspect"):
                self.assertNotIn("drafts", self.ask("questions", action))
        self.manifest.unlink()
        with patch.object(cli, "inventory", side_effect=AssertionError), patch.object(cli, "local_inventory", side_effect=AssertionError):
            report = self.ask(*private)
        before, now = report["answers"]
        self.assertFalse(report["replayed"])
        self.assertNotIn("cases", json.dumps(report))
        self.assertEqual([(x["name"], x["measure"], x["draft_status"]) for x in (before, now)],
                         [("before", "seen", "changed"), ("now", "answer", "same bytes")])
        self.assertEqual([x["title"] for x in report["drafts"]], ["Revised"])
        self.assertEqual(len(report["errors"]), 4)
        self.assertTrue(any("answer bad" in error and "SCOPE/NAME" in error for error in report["errors"]))
        with redirect_stdout(StringIO()) as text, redirect_stderr(StringIO()):
            cli.show(report)
        self.assertIn("itl questions resume before --draft revisit", text.getvalue())
        question.unlink()
        self.assertEqual(self.ask(*private)["answers"][0]["draft_status"], "unavailable")
        self.ws.journal = self.ws.journal.with_name("another-worktree")
        self.assertEqual(self.ask(*private), dict(answers=[], drafts=[], errors=[], replayed=False))

    def test_resume_recovers_effective_measure_and_routes_without_overwriting_later_edits(self):
        query = ("ask", "one/review")
        with redirect_stdout(StringIO()):
            self.ask("questions", "copy", "one/review", "old")
        saved = self.ask(*query, "--draft", "old", "--measure", "seen", "--source", "item",
                         "--via", "a", "--save", "first")
        old = self.ws.draft("one/review", "old")
        old.write_bytes(encode(dict(PAIRS, title="Later")))
        resume = ("questions", "resume", "first", "--pin", saved["saved"]["sha256"])
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.ask(*resume, "--draft", "old")
        self.assertEqual(json.loads(old.read_bytes())["title"], "Later")
        result = self.ask(*resume, "--draft", "new")
        draft = Path(result["created"])
        self.assertEqual(result["definition_sha256"], pin(draft.read_bytes()))
        spec = json.loads(draft.read_bytes())
        self.assertEqual(spec["question"]["measure"], "seen")
        self.assertEqual(spec["routes"], dict(source="item", via="a"))
        self.assertEqual(spec["title"], PAIRS["title"])
        self.assertFalse(draft.stat().st_mode & 0o077)
        again = self.ask(*query, "--draft", "new", "--save", "next")
        self.assertEqual(again["results"][0]["cases"], saved["results"][0]["cases"])
        self.assertNotIn("default_measure", again["results"][0])
        pair = self.ask("questions", "compare", "first", "next")
        self.assertFalse(pair["comparison"]["same"]["question"])
        self.assertEqual(pair["comparison"]["settings"], dict(fields=[], calculation_fields=[]))
        with redirect_stdout(StringIO()) as text:
            cli.show(pair)
        self.assertIn("Same settings for case readings", text.getvalue())
        self.assertEqual(pin(self.ws.answer("first").read_bytes()), saved["saved"]["sha256"])

    def test_received_resume_checks_packet_and_original_before_writing_to_an_explicit_target(self):
        saved = self.ask("ask", "one/review", "--save", "old")
        file = self.ws.answer("old")
        evidence = self.root / "projects/one/fixtures/data.jsonl"
        args = ("questions", "resume", "--file", str(file), "--inventory", str(evidence), "--draft", "mine")
        expected = saved["saved"]["sha256"]
        with self.assertRaisesRegex(ValueError, "destination"):
            self.ask(*args, "--pin", expected)
        for target in ("unregistered/trial", "global/trace", "two/../trial", "/abs", "two/.."):
            with self.assertRaises(ValueError):
                self.ask(*args, "--pin", expected, "--as", target)
        args += ("--as", "two/trial")
        with self.assertRaisesRegex(ValueError, "answer pin mismatch"):
            self.ask(*args, "--pin", "0"*64)
        payload = file.read_bytes()
        altered = json.loads(payload)
        altered["report"]["results"][0]["pairs"][0]["same"] = 99
        file.write_bytes(encode(altered) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*args, "--pin", pin(file.read_bytes()))
        file.write_bytes(payload)
        evidence.write_bytes(Ledger().export())
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*args, "--pin", expected)
        self.assertFalse(self.ws.private("work").exists())
        evidence.write_bytes(self.h.export())
        result = self.ask(*args, "--pin", expected)
        self.assertEqual(Path(result["created"]), self.ws.draft("two/trial", "mine"))
        self.assertEqual(Path(result["created"]).read_bytes(), encode(PAIRS))
        self.assertTrue(result["resumed"]["pinned"])
        self.assertEqual(self.ask("ask", "two/trial", "--draft", "mine")["results"][0]["cases"],
                         saved["results"][0]["cases"])
        self.assertFalse((self.root / "projects/two/questions/trial.json").exists())

    def test_private_support_starts_from_a_named_input_and_preserves_threshold_outcomes(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("private id", "line 1", "yes", origin="A")
        p.evidence("second", "line 2", "no", origin="B")
        p.evidence("third", "line 3", "abstain", origin="C")
        p.case("split", "plan", {"tally": ["private id", "second"]})
        p.case("never", "plan", {"tally": ["second"]})
        p.case("unknown", "plan", {"tally": ["third", "private id"]})
        self.put("projects/one/fixtures/ballot.jsonl", p.ledger.export())
        self.manifest.write_text(self.config + '[projects.one.inputs.other]\nfixture="ballot.jsonl"\n'
                                 f'sha256="{p.ledger.revision}"\n[projects.one.inputs.other.group_notes]\n'
                                 'tally="Count every ballot."\n')
        with patch.object(cli, "inventory", side_effect=AssertionError):
            self.assertNotIn("group_notes", self.ask("questions", "list")["inputs"]["one/other"])
            inspected = self.ask("questions", "inspect", "--project", "one")
            self.assertNotIn("group_notes", inspected["inputs"]["one"])
            self.assertEqual(inspected["inputs"]["one/other"]["group_notes"], {"tally": "Count every ballot."})
            with redirect_stdout(StringIO()) as text:
                cli.show(inspected, root=self.ws.root)
            self.assertIn('Group "tally" · Count every ballot.', text.getvalue())
            self.assertIn("configured inventory pin " + p.ledger.revision, text.getvalue())
        cmd = ("questions", "fields", "--project", "one", "--input", "other")
        listed = self.ask(*cmd)
        self.assertNotIn("private id", json.dumps(listed))
        stats = listed["fields"]["case"]["support_groups"]["tally"]
        self.assertEqual(stats, dict(records=3, project_note="Count every ballot."))
        group = (*cmd, "--support", "tally")
        profile = self.ask(*group)
        self.assertEqual(profile["support"]["slots"], 5)
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.ask(*group, "--complete")
        spec = json.loads(out.getvalue())
        self.assertEqual(spec["rule"], {"type": "all"})
        self.assertIn("Count every ballot.", err.getvalue())
        self.assertEqual(spec["input"], "other")
        self.assertNotIn("private id", out.getvalue())
        self.assertNotIn("Count every ballot.", out.getvalue())
        for n in ("1", "2"):
            draft = self.ask(*group, "--threshold", n, "yes", "no", "--draft", "vote", "v" + n)
            self.assertEqual(draft["support"]["unrecognized"], 1)
            self.assertFalse(draft["support"]["unseen"])
            answer = self.ask("ask", "one/vote", "--draft", "v" + n, "--save", "t" + n)
        with redirect_stdout(StringIO()) as warnings:
            cli.show(draft)
        self.assertIn('Unrecognized "abstain"', warnings.getvalue())
        self.assertIn("no cases evaluated", warnings.getvalue())
        self.assertNotIn("private id", warnings.getvalue())
        change = self.ask("questions", "compare", "t1", "t2")["comparison"]
        self.assertEqual(change["different_values"], ["split"])
        self.assertEqual(change["lost"], ["unknown"])
        self.assertEqual(change["unchanged"], ["never"])
        self.ask(*group, "--threshold", "2", "yes", "no", "--outcomes", "elect", "defer",
                 "--draft", "vote", "custom")
        named = self.ask("ask", "one/vote", "--draft", "custom")["results"][0]["cases"]
        self.assertEqual(named["split"]["value"], "defer")
        self.assertEqual(named["unknown"]["possible"], ["defer", "elect"])
        trial = ("questions", "challenge", "t1", "--draft", "one/vote", "custom")
        report = self.ask(*trial, "--save", "renamed")
        tests = report["comparison"]["thresholds"]
        self.assertEqual(tests["met_only_left"], ["split"])
        self.assertEqual(tests["same_result_new_label"], ["never"])
        self.assertEqual(tests["determined_only_left"], ["unknown"])
        self.assertEqual(self.ask("questions", "compare", "t1", "renamed")["comparison"]["thresholds"], tests)
        focused = self.ask(*trial, "--case", "unknown")
        before, after = cli.focused_challenge(focused)["answers"]
        self.assertTrue(before["threshold"]["met"])
        self.assertEqual(after["threshold"], dict(choice="yes", lower=1, upper=2, minimum=2, met=None))
        checked = self.ask("questions", "verify", "renamed", "--case", "unknown")
        self.assertEqual(checked["readings"]["unknown"]["threshold"], after["threshold"])
        with redirect_stdout(StringIO()) as text:
            cli.show(report)
            cli.show(self.ask("questions", "compare", "t1", "renamed", "--cross", "--case", "unknown"))
            cli.show(checked)
        for part in ("Same test result, different label 1", "Different test result 1 of 2",
                     'Possible count of "yes" 1 to 2 · minimum 2 · unresolved', "Thresholds on right evidence"):
            self.assertIn(part, text.getvalue())
        self.assertNotIn("Count every ballot.", self.ws.answer("t1").read_text())
        draft = self.ask(*group, "--agreement", "2", "--draft", "vote", "agree")
        challenge = self.ask("questions", "challenge", "t2", "--with", draft["created"])
        self.assertEqual(challenge["proposal"]["counts"], {"unresolved": 3})
        with redirect_stdout(StringIO()) as text:
            for item in (listed, profile, draft, answer):
                cli.show(item)
        for part in ("--support tally", "Count every ballot.", "3 distinct required IDs",
                     '"below" · 2 · ["split", "never"]', "challenge NAME --with"):
            self.assertIn(part, text.getvalue())

    def test_support_draft_checks_groups_and_arguments_before_writing(self):
        h = Ledger()
        h.add("one", "case", "plan", facts=dict(groups={"empty": [], "partial": ["absent"], "--all": []}))
        h.add("two", "case", "plan", facts=dict(groups={"empty": [], "--all": []}))
        self.manifest.write_text(self.config.replace(self.h.revision, h.revision))
        self.put("projects/one/fixtures/data.jsonl", h.export())
        fields = ("questions", "fields", "--project", "one")
        with redirect_stdout(StringIO()) as out:
            cli.show(self.ask(*fields))
        self.assertIn('"partial" · unavailable', out.getvalue())
        self.assertIn("--support=--all", out.getvalue())
        self.assertEqual(self.ask(*fields, "--support=--all")["support"]["empty"], 2)
        group = ("--support", "empty")
        for args in [("--complete",), group, ("--support", "partial", "--complete"),
                     (*group, "--threshold", "2", "yes", "yes"), (*group, "--threshold", "a", "yes", "no"),
                     (*group, "--complete", "--outcomes", "a", "b"),
                     (*group, "--agreement", "0"), (*group, "--complete", "--where", "x", "1"),
                     (*group, "--complete", "--by", "x")]:
            with self.assertRaises(ValueError):
                self.ask(*fields, *args, "--draft", "trial", "copy")
        self.assertFalse(self.ws.draft("one/trial", "copy").exists())
        report = self.ask(*fields, *group, "--threshold", "1", "yes", "no", "--draft", "trial", "copy")
        self.assertEqual(report["support"]["unseen"], ["yes", "no"])
        self.assertEqual(report["support"]["maximum"], 0)
        self.manifest.write_text(self.manifest.read_text() + '[projects.one.group_notes]\nempty=2\n')
        with self.assertRaisesRegex(ValueError, "group_notes"):
            self.ask(*fields)
        self.assertEqual(self.ask("ask", "one/trial", "--draft", "copy")["results"][0]["counts"], {"incomplete": 2})

    def test_project_notes_explain_case_conditions_without_changing_the_saved_calculation(self):
        self.config += ('[projects.one.field_notes.vote]\nseen="Did this reviewer see the menu?"\n'
                        '[projects.one.inputs.other]\nfixture="data.jsonl"\n'
                        f'sha256="{self.h.revision}"\n[projects.one.inputs.other.field_notes.vote]\nseen="Alternative"\n')
        self.manifest.write_text(self.config)
        fields = ("questions", "fields", "--project", "one")
        note = "Did this reviewer see the menu?"
        self.assertEqual(self.ask(*fields)["fields"]["vote"]["fields"]["seen"]["project_note"], note)
        with patch.object(cli, "inventory", side_effect=AssertionError):
            self.manifest.write_text(self.config.replace('fixture="data.jsonl"', 'source="unavailable"'))
            inspected = self.ask("questions", "inspect", "--project", "one")
            self.assertFalse(inspected["errors"])
            self.assertEqual(inspected["inputs"]["one"]["binding"], "unbound")
            self.assertEqual(inspected["inputs"]["one/other"]["field_notes"]["vote"]["seen"], "Alternative")
            with redirect_stdout(StringIO()) as text:
                cli.show(inspected, root=self.ws.root)
            self.assertIn('Field "vote" "seen" · ' + note, text.getvalue())
            self.manifest.write_text(self.config)
        values = self.ask(*fields, "--values", "vote", "seen", "--input", "other")
        self.assertEqual(values["discovery"]["project_note"], "Alternative")
        template = (*fields, "--template", "vote", "answer", "--by", "user", "--pair", "phase", "z", "a")
        when = ("--when", "z", "seen", "true")
        with self.assertRaisesRegex(ValueError, "with --pair"):
            self.ask(*fields, *when)
        for extra in (when, ("--when", "a", "seen", "raw"), ("--when", "a", "missing", "true")):
            with self.assertRaises(ValueError):
                self.ask(*template, *when, *extra, "--draft", "choice", "other")
        data = self.ask(*template, *when, "--draft", "choice", "trial")
        self.assertEqual(data["preview"]["project_notes"], dict(seen=note))
        self.assertEqual(data["preview"]["eligibility"]["eligible"], 1)
        result = self.ask("ask", "one/choice", "--draft", "trial", "--save", "yes")
        self.assertNotIn(note, self.ws.answer("yes").read_text())
        self.manifest.write_text(self.config.replace(note, "Updated display note"))
        self.assertTrue(self.ask("questions", "verify", "yes", "--pin", result["saved"]["sha256"])["pinned"])
        self.ask(*template, "--when", "z", "seen", "false", "--draft", "choice", "other")
        other = self.ask("ask", "one/choice", "--draft", "other", "--save", "no")
        self.assertEqual(other["results"][0]["pairs"][0]["changed"], 0)
        report = self.ask("questions", "compare", "no", "yes", "--case", "B")
        self.assertEqual(report["comparison"]["pairs"][0]["entered"]["changed"], ["B"])
        self.assertFalse(report["comparison"]["pairs"][0]["gained"])
        with redirect_stdout(StringIO()) as text:
            for row in (data, result, other, report, values):
                cli.show(row)
        for message in (note, "Case eligibility · excluded", "Newly eligible · changed 1", "Alternative"):
            self.assertIn(message, text.getvalue())
        self.manifest.write_text(self.config.replace('"Alternative"', '42'))
        inspected = self.ask("questions", "inspect", "--project", "one")
        self.assertIn("field_notes", inspected["errors"][0])
        self.assertEqual(inspected["inputs"]["one"]["field_notes"]["vote"]["seen"], note)
        with self.assertRaisesRegex(ValueError, "field_notes"):
            self.ask(*fields, "--input", "other")
        self.assertEqual(self.ask("questions", "verify", "yes")["result_sha256"],
                         result["results"][0]["result_sha256"])

    def test_find_arm_labels_and_save_an_ordered_private_question(self):
        command = ("questions", "fields", "--project", "one")
        values = self.ask(*command, "--values", "vote", "phase", "--where", "seen", "true")
        self.assertEqual(values["discovery"]["values"], [dict(value=k, count=1, first=k) for k in ("z", "a")])
        with redirect_stdout(StringIO()) as text:
            cli.show(values)
        self.assertIn("2 distinct values", text.getvalue())
        template = (*command, "--template", "vote", "answer", "--by", "user")
        with self.assertRaisesRegex(ValueError, "occurs in .*phase"):
            self.ask(*template, "--pair", "seen", "z", "a", "--draft", "pair", "trial")
        self.assertFalse(self.ws.draft("one/pair", "trial").exists())
        with self.assertRaisesRegex(ValueError, "JSON value"):
            self.ask(*template, "--where", "phase", "z")
        pair = (*template, "--pair", "phase", "z", "a", "--also", "seen", "--by", "seen")
        with self.assertRaisesRegex(ValueError, "measured outcome"):
            self.ask(*pair)
        pair = (*template, "--pair", "phase", "z", "a", "--also", "seen")
        for extra in [("--expect", "true"), ("--matches", "uses", "note", "vote"), ("--group-by", "seen")]:
            with self.assertRaisesRegex(ValueError, "omit"):
                self.ask(*pair, *extra)
        with redirect_stdout(StringIO()) as text, redirect_stderr(StringIO()) as hint:
            self.ask(*pair)
        self.assertEqual(json.loads(text.getvalue())["question"]["arms"], ["z", "a"])
        self.assertIn("missing per arm", hint.getvalue())
        data = self.ask(*pair, "--draft", "pair", "trial")
        self.assertEqual(data["preview"]["missing"], dict(z=0, a=0))
        cmd = ("ask", "one/pair", "--draft", "trial")
        first = self.ask(*cmd, "--save", "before", "--case", "B")
        self.assertEqual(first["results"][0]["pairs"][0]["changed_ids"], ["B"])
        self.assertEqual(first["citation"]["sources"], dict(z="test", a="test"))
        self.ask(*cmd, "--measure", "seen", "--save", "after")
        delta = self.ask("questions", "compare", "before", "after")
        self.assertEqual(delta["comparison"]["pairs"][0]["became_equal"], ["B"])
        proposal = self.put("proposal.json", Path(data["created"]).read_bytes())
        self.assertEqual(self.ask("questions", "challenge", "after", "--with", str(proposal))["comparison"]
                         ["pairs"][0]["became_different"], ["B"])
        self.assertTrue(self.ask("questions", "verify", "before", "--pin", first["saved"]["sha256"])["pinned"])
        with self.assertRaisesRegex(ValueError, 'measures.*extra'):
            self.ask(*cmd, "--measure", "extra")
        missing = self.ask(*template, "--pair", "phase", "z", "missing", "--draft", "pair", "gap")
        self.assertEqual(missing["preview"]["missing"], dict(z=0, missing=1))
        self.assertEqual(self.ask("ask", "one/pair", "--draft", "gap")["results"][0]["pairs"][0]["unresolved"], 1)
        self.ask(*template, "--expect", '"yes"', "--draft", "single", "trial")
        self.assertEqual(self.ask("ask", "one/single", "--draft", "trial")["results"][0]["unresolved_ids"], ["B"])

    def test_same_as_draft_replays_both_ratings_and_suggests_fixture_checks(self):
        old = self.h.revision
        self.h.add("late", "vote", "line 7", facts=dict(phase="a", answer="yes", second="no"))
        self.put("projects/one/fixtures/data.jsonl", self.h.export())
        self.manifest.write_text(self.config.replace(old, self.h.revision))
        base = ("questions", "fields", "--project", "one")
        cmd = (*base, "--template", "vote", "answer", "--same-as", "second")
        for extra in (("--by", "second"), ("--where", "second", '"no"'), ("--repeats", "--by", "user"),
                      ("--pair", "phase", "z", "a"), ("--matches", "from", "data", "seen"),
                      ("--expect", "1")):
            with self.assertRaises(ValueError):
                self.ask(*cmd, *extra)
        with self.assertRaisesRegex(ValueError, "--template"):
            self.ask(*base, "--same-as", "second")
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.ask(*cmd[:-1], "absent")
        trial = self.ask(*cmd, "--group-by", "phase", "--draft", "ratings", "first")
        saved = self.ask("ask", trial["question"], "--draft", "first", "--save", "both")
        row, = saved["results"]
        self.assertEqual(row["counts"], dict(expected=0, unexpected=1, unresolved=2))
        self.assertEqual(row["unresolved_ids"], ["a", "z"])
        lookup = self.ask("questions", "where", "late", "--answer", "both")
        study = lookup["lookup"]["studies"]["one/ratings"]
        self.assertEqual(study["same_as"], "second")
        self.assertEqual(study["matches"][0]["record"]["values"], dict(answer="yes", second="no"))
        with redirect_stdout(StringIO()) as text:
            cli.show(self.ask(*base))
            cli.show(saved)
            cli.show(lookup)
        for phrase in ("--same-as OTHER_FIELD", "answer matches second on the same record",
                       "2 · second (unavailable)", 'second · "no"', "late · line 7",
                       "itl questions diff one/ratings first --input default --check=late --check=a"):
            self.assertIn(phrase, text.getvalue())
        self.ask(*cmd, "--expect", "false", "--draft", "different", "other")
        report = self.ask("questions", "challenge", "both", "--draft", "one/different", "other", "--case", "late")
        self.assertEqual(report["comparison"]["cleared"], ["late"])
        Path(trial["created"]).unlink()
        with redirect_stdout(StringIO()) as text:
            cli.show(self.ask("questions", "verify", "both", "--pin", saved["saved"]["sha256"], "--show"))
        self.assertNotIn("--check=", text.getvalue())
        path = self.ws.answer("both")
        altered = json.loads(path.read_bytes())
        altered["report"]["results"][0]["cases"]["late"]["records"][0]["values"]["second"] = "changed"
        path.write_bytes(encode(altered) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask("questions", "verify", "both")

    def test_repeats_draft_keeps_the_late_conflict_visible_in_preview_lookup_and_replay(self):
        old = self.h.revision
        for i in range(7):
            self.h.add("r" + str(i), "vote", "sheet", facts=dict(user="B", seen=True if i < 5 else None))
        self.h.add("end", "vote", "last line", facts=dict(user="B", seen=False))
        self.put("projects/one/fixtures/data.jsonl", self.h.export())
        self.manifest.write_text(self.config.replace(old, self.h.revision))
        cmd = ("questions", "fields", "--project", "one", "--template", "vote", "seen", "--repeats")
        for more in ((), ("--by", "user", "--pair", "phase", "z", "a"),
                     ("--by", "user", "--matches", "from", "data", "seen"), ("--by", "user", "--expect", "0")):
            with self.assertRaisesRegex(ValueError, "repeats"):
                self.ask(*cmd, *more)
        trial = self.ask(*cmd, "--by", "user", "--draft", "consistent", "private")
        name = "one/consistent"
        saved = self.ask("ask", name, "--draft", "private", "--save", "today")
        result, = saved["results"]
        self.assertEqual(result["counts"], dict(expected=0, unexpected=1, unresolved=0))
        self.assertEqual(result["repeats"]["pairs"], dict(same=21, changed=7, unresolved=17))
        lookup = self.ask("questions", "where", "end", "--answer", "today")
        hit, = lookup["lookup"]["studies"][name]["matches"]
        self.assertIs(hit["value"], False)
        self.assertEqual(hit["repeats"]["first_change"], ["z", "end"])
        with redirect_stdout(StringIO()) as text:
            cli.show(saved)
            cli.show(lookup)
        for phrase in ("First disagreement · z / end", "end · last line", "r5 · sheet", "7 disagree", "of 10 records"):
            self.assertIn(phrase, text.getvalue())
        self.assertNotIn("r4 · sheet", text.getvalue())
        draft = Path(trial["created"])
        self.put("projects/one/questions/consistent.json", draft.read_bytes())
        draft.unlink()
        self.assertEqual(self.ask("ask", name)["results"][0]["cases"], result["cases"])
        self.assertTrue(self.ask("questions", "verify", "today", "--pin", saved["saved"]["sha256"])["pinned"])
        path = self.ws.answer("today")
        altered = json.loads(path.read_bytes())
        altered["report"]["results"][0]["repeats"]["pairs"]["changed"] = 0
        path.write_bytes(encode(altered) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask("questions", "verify", "today")

    def test_count_composite_cases_across_inputs_without_matching_record_ids(self):
        other = Ledger()
        other.add("first", "input", "test")
        for row in self.h.rows(1):
            other.add("new-" + row["id"], "vote", "second", facts=dict(row["facts"], seen=False),
                      links=[("from", "first", "data")])
        self.manifest.write_text(self.config + f'[projects.one.inputs.next]\nfixture="next.jsonl"\nsha256="{other.revision}"\n')
        self.put("projects/one/fixtures/next.jsonl", other.export())
        fields = ("questions", "fields", "--project", "one")
        keys = ("--by", "user", "--by", "phase")
        template = (*fields, "--template", "vote", "answer", *keys)
        with self.assertRaisesRegex(ValueError, "--matches from data target"):
            self.ask(*template, "--matches", "data", "input", "target")
        first = self.ask(*template, "--expect", '"yes"', "--draft", "pass", "trial")
        spec = json.loads(Path(first["created"]).read_bytes())
        self.assertEqual(spec["schema"], "itl-frequency/v2")
        self.assertEqual(spec["question"]["by"], ["user", "phase"])
        self.ask(*fields, "--template", "vote", "seen", *keys, "--expect", "true", "--draft", "seen", "trial")
        before = self.ask("ask", "one/pass", "--draft", "trial", "--save", "old")
        self.ask("ask", "one/seen", "--draft", "trial", "--input", "next", "--save", "new")
        cmd = ("questions", "compare", "old", "new", "--cross")
        report = self.ask(*cmd)
        key = '["B","a"]'
        self.assertEqual(report["crossed"]["expected_on_both"]["examples"], {"one": key})
        focus = self.ask(*cmd, "--case", key)["crossed"]
        self.assertEqual([cell["case"]["records"][0]["id"] for cell in focus["cells"]], ["a", "a", "new-a", "new-a"])
        with redirect_stdout(StringIO()) as text:
            for data in (self.ask(*fields), first, before, report):
                cli.show(data)
        for phrase in ("Other --input names · next", "Case fields in order", "--case='" + key + "'",
                       "Expected on both inputs", "expected once and unexpected once"):
            self.assertIn(phrase, text.getvalue())
        self.assertTrue(self.ask("questions", "verify", "old", "--pin", before["saved"]["sha256"])["pinned"])

    def test_first_private_question_from_a_checked_inventory_through_adoption(self):
        old = self.h.revision
        self.h.add("last", "vote", "log", facts=dict(answer="yes", seen=True),
                   links=[("uses", "a", "earlier")])
        self.h.add("lost", "vote", "log", facts=dict(seen=True), gaps=dict(answer="late"),
                   links=[("uses", "a", "earlier"), ("uses", "a", "earlier")])
        fixture = self.put("projects/one/fixtures/data.jsonl", self.h.export())
        self.manifest.write_text(self.config.replace(old, self.h.revision))
        command = ("questions", "fields", "--project", "one")
        with patch.object(cli, "inventory", wraps=cli.inventory) as read:
            self.assertEqual(self.ask("questions", "list")["inputs"]["one"]["input"], "default")
            self.ask("questions", "inspect")
            with self.assertRaisesRegex(ValueError, "fields --project one"):
                self.ask(*command, "--input", "data")
            read.assert_not_called()
            data = self.ask(*command)
            self.assertEqual(read.call_count, 1)
        votes = data["fields"]["vote"]
        self.assertEqual(votes["fields"]["answer"], dict(present=3, gaps=1))
        self.assertEqual(votes["links"][-1], dict(relation="uses", label="earlier",
                                                 records=2, occurrences=3, multiple=1))
        self.assertNotIn("yes", json.dumps(data))
        template = (*command, "--template", "vote", "answer", "--where", "seen", "true", "--group-by", "seen")
        with self.assertRaisesRegex(ValueError, "use relation uses"):
            self.ask(*template, "--matches", "vote", "earlier", "answer")
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
            self.ask(*template, "--expect", '"yes"')
        self.assertEqual(json.loads(out.getvalue())["expected"], ["yes"])
        query = (*template, "--matches", "uses", "earlier", "answer", "--draft", "same", "trial")
        with self.assertRaisesRegex(ValueError, "new question name without the project prefix"):
            self.ask(*query[:-2], "one/review", "trial")
        with self.assertRaisesRegex(ValueError, "new question name.*copy one/review TRIAL"):
            self.ask(*query[:-2], "review", "trial")
        self.assertFalse(self.ws.draft("one/review", "trial").exists())
        born = self.ask(*query)
        draft = Path(born["created"])
        self.assertFalse(draft.is_relative_to(self.ws.root))
        self.assertEqual(draft.stat().st_mode & 0o077, 0)
        with self.assertRaises(FileExistsError):
            self.ask(*query)
        target = self.ws.root / born["target"]
        self.assertFalse(target.exists())
        with self.assertRaisesRegex(ValueError, "qualified"):
            self.ask("ask", "one/same")
        saved = self.ask("ask", "one/same", "--draft", "trial", "--save", "new", "--case", "last")
        answer, = saved["results"]
        self.assertNotIn("maintained_sha256", saved)
        self.assertEqual(answer["counts"], dict(expected=1, unexpected=0, unresolved=3))
        self.assertEqual(answer["breakdown"]["groups"][0]["key"], [True])
        focused = self.ask("questions", "verify", "new", "--case", "last")
        hit = focused["readings"]["last"]
        self.assertEqual(hit["case"], answer["cases"]["last"])
        self.assertEqual(list(hit["linked"]), [hit["case"]["records"][0]["compared_to"]])
        with redirect_stdout(StringIO()) as out:
            cli.show(focused)
        self.assertIn("matches answer via uses / earlier", out.getvalue())
        self.assertIn("Link 0", out.getvalue())
        with redirect_stdout(StringIO()) as out:
            cli.show(self.ask("ask", "one/same", "--draft", "trial"))
        self.assertIn("last (match)", out.getvalue())
        self.assertIn("a (unresolved)", out.getvalue())
        with redirect_stdout(StringIO()) as out:
            self.ask("questions", "diff", "one/same", "trial")
        self.assertTrue(out.getvalue().startswith("--- /dev/null\n+++ b/" + born["target"]))
        self.assertFalse(target.exists())
        target.write_bytes(draft.read_bytes())
        draft.unlink()
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.ask(*query)
        self.ask("ask", "one/same", "--save", "kept")
        compare = self.ask("questions", "compare", "new", "kept", "--case", "last")
        self.assertFalse(compare["comparison"]["details"])
        cross = self.ask("questions", "compare", "new", "kept", "--case", "last", "--cross")
        challenge = self.ask("questions", "challenge", "new", "--case", "last", "--with", str(target))
        self.assertEqual(cli.focused_challenge(challenge)["answers"][0]["linked"], answer["linked"])
        for report in (saved, compare, cross, challenge):
            with redirect_stdout(StringIO()) as out:
                cli.show(report)
            self.assertIn('Link 0 · a · answer "yes"', out.getvalue())
        target.write_text("broken")
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.ask(*query)
        self.assertEqual(self.ask("questions", "verify", "new")["result_sha256"], answer["result_sha256"])
        fixture.write_bytes(fixture.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.ask(*query)
        self.assertFalse(draft.exists())

    def test_recovery_replays_before_unmasking_and_keeps_the_withdrawal_private(self):
        from itl_support import Projection
        p = Projection()
        for key, value in zip("abc", ["yes", "no", "no"], strict=True):
            p.evidence(key, "intact-" + key, value, origin="lost")
        p.evidence("d", "another case", "yes")
        p.case("ballot", "plan", {"votes": list("abc")})
        p.case("elsewhere", "plan", {"votes": ["d"]})
        source = self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="votes",
                    title="Winner?", examples=[], assumptions="Two yes votes win.",
                    rule=dict(type="threshold", choices=["yes", "no"], outcomes=["win", "lose"], minimum=2))
        path = self.put("projects/one/questions/votes.json", encode(spec))
        cmd = ("questions", "recovery")
        for name, extra in (("intact", []), ("sweep", ["--withdraw-each"])):
            self.ask("ask", "one/votes", *extra, "--save", name)
            with self.assertRaisesRegex(ValueError, "--without"):
                self.ask(*cmd, name)
        saved = self.ask("ask", "one/votes", "--without-origin", "lost", "--save", "empty")
        packet = self.ws.answer("empty")
        original = packet.read_bytes()
        self.assertNotIn(b"intact-a", original)
        path.write_bytes(encode(dict(spec, rule={"type": "all"})))
        local = self.ask(*cmd, "empty", "--case", "ballot")
        self.manifest.unlink()
        flags = (*cmd, "--file", str(packet), "--inventory", str(source), "--case", "ballot")
        with self.assertRaisesRegex(ValueError, "pin"):
            self.ask(*flags)
        remote = self.ask(*flags, "--pin", saved["saved"]["sha256"])
        table = remote["recovery"]
        self.assertEqual(table, local["recovery"])
        self.assertEqual(pin(encode(table)), remote["recovery_sha256"])
        self.assertEqual(table["view_sha256"], saved["results"][0]["view_sha256"])
        self.assertEqual(table["cases"]["ballot"]["restore"], ["b", "c"])
        self.assertNotIn("d", table["citations"])
        with redirect_stdout(StringIO()) as text:
            cli.show(remote)
        for part in ("intact inventory", "withheld values", "minimum 2", "intact-b", "1 of 2", "determined lose"):
            self.assertIn(part, text.getvalue())
        target = "--file ANSWER --pin SHA256 --inventory FILE"
        self.assertIn("fields " + target + " --support votes --complete --draft global/complete trial", text.getvalue())
        self.assertIn("challenge " + target + " --draft global/complete trial", text.getvalue())
        with redirect_stdout(StringIO()) as text:
            cli.show(self.ask(*cmd, "empty", "--inventory", str(source), "--pin", saved["saved"]["sha256"]))
        self.assertIn("fields --answer empty --pin SHA256 --inventory FILE --support votes", text.getvalue())
        self.assertIn("challenge empty --pin SHA256 --inventory FILE --draft", text.getvalue())
        self.assertNotIn("--project", text.getvalue())
        self.assertNotIn(str(source), text.getvalue())
        self.assertEqual(original, packet.read_bytes())
        source.write_bytes(p.ledger.export() + b" ")
        with self.assertRaises(ValueError):
            self.ask(*flags, "--pin", saved["saved"]["sha256"])
        source.write_bytes(p.ledger.export())
        forged = json.loads(original)
        forged["report"]["results"][0]["cases"]["elsewhere"]["value"] = "win"
        packet.write_bytes(encode(forged) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*flags, "--pin", pin(packet.read_bytes()))

    def test_recovery_replays_shared_returns_and_distinguishes_partial_answers_from_restorations(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("shared", "catalog#1", "A", origin="box")
        p.evidence("missing", "catalog#2", "B", origin="box")
        p.evidence("known", "catalog#3", "C", origin="desk")
        p.evidence("gap", "catalog#4", gap="illegible", origin="box")
        p.case("one", "list", {"index": ["shared"]})
        p.case("two", "list", {"index": ["shared", "known"]})
        p.case("three", "list", {"index": ["shared", "missing"]})
        p.case("four", "list", {"index": ["gap"]})
        source = self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="index",
                    title="Section?", examples=[], assumptions="One visible section",
                    rule=dict(type="agreement", minimum=1))
        path = self.put("projects/one/questions/section.json", encode(spec))
        saved = self.ask("ask", "one/section", "--without-origin", "box", "--save", "offline")
        packet = self.ws.answer("offline")
        original = packet.read_bytes()
        self.assertNotIn(b"catalog#1", original)
        path.unlink()
        cmd = ("questions", "recovery", "offline")
        sweep = self.ask(*cmd, "--restore-each")
        shared = self.ask(*cmd, "--id", "shared")
        self.assertEqual(shared["recovery"]["trials"], sweep["recovery"]["trials"][:1])
        self.assertEqual(shared["recovery"]["roster"], ["one", "two", "three"])
        self.assertNotIn("gap", shared["recovery"]["gap_sources"])
        with redirect_stdout(StringIO()) as text:
            cli.show(self.ask("questions", "private"))
            cli.show(sweep)
            cli.show(shared)
            cli.show(self.ask(*cmd, "--id", "gap"))
        for part in ("recovery offline --restore-each", "restored 1 · one", "lost 1 · two",
                     "provisional 1 · three", "catalog#3", "still a gap · illegible", "--complete --draft"):
            self.assertIn(part, text.getvalue())
        with self.assertRaisesRegex(ValueError, "withheld"):
            self.ask(*cmd, "--id", "known")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.ask(*cmd, "--case", "one", "--restore-each")
        self.manifest.unlink()
        flags = ("questions", "recovery", "--file", str(packet), "--inventory", str(source), "--restore-each")
        remote = self.ask(*flags, "--pin", saved["saved"]["sha256"])
        self.assertEqual(remote["recovery"], sweep["recovery"])
        self.assertEqual(pin(encode(remote["recovery"])), sweep["recovery_sha256"])
        self.assertEqual(packet.read_bytes(), original)
        with self.assertRaisesRegex(ValueError, "pin"):
            self.ask(*flags, "--pin", "0" * 64)

    def test_grouping_single_losses_preserves_the_trials_and_view_boundary(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("a", "one", "A")
        p.evidence("b", "two", "B")
        p.case("first", "plan", {"marks": ["a"]}, arm="one", round=1)
        p.case("other", "plan", {"marks": ["a", "b"]}, arm="one", round=2)
        path = self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="marks",
                    title="Complete?", examples=[], assumptions="All marks.", rule=dict(type="all"))
        self.put("projects/one/questions/marks.json", encode(spec))
        self.ask("ask", "one/marks", "--without", "b", "--save", "partial")
        saved = self.ask("ask", "one/marks", "--withdraw-each", "--save", "intact")
        cmd = ("questions", "impact")
        options = ("--group-by", "arm", "--group-by", "round", "--by-link", "cites")
        local = self.ask(*cmd, "intact", *options)
        self.assertEqual(local["impact_sha256"], self.ask(*cmd, "intact")["impact_sha256"])
        self.assertEqual(local["breakdown_sha256"], pin(encode(local["breakdown"])))
        with self.assertRaisesRegex(ValueError, "intact view"):
            self.ask(*cmd, "partial", *options)
        for flags in (("--by-origin",), ("--id", "a")):
            with self.assertRaisesRegex(ValueError, "group single withdrawals"):
                self.ask(*cmd, "intact", *options, *flags)
        self.manifest.unlink()
        packet = self.ws.answer("intact")
        outside = (*cmd, "--file", str(packet), "--inventory", str(path))
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*outside, *options, "--pin", "0" * 64)
        args = (*outside, "--pin", saved["saved"]["sha256"])
        self.assertEqual(self.ask(*args, *options)["breakdown"], local["breakdown"])
        focused = self.ask(*args, *options, "--case", "other")
        group, = focused["breakdown"]["groups"]
        self.assertEqual(group["key"], ["one", 2, ["marks"]])
        self.assertEqual(group["pairs"], {"lost": [["other", "a"], ["other", "b"]]})
        self.assertEqual(list(focused["cases"]), ["other"])
        with redirect_stdout(StringIO()) as out:
            cli.show(local)
            cli.show(focused)
            cli.show(self.ask(*args, "--by-origin"))
            cli.show(self.ask("questions", "fields", "--answer", "intact", "--inventory", str(path)))
        for phrase in ("one pair per case", "cites labels", "pairs 2", "lost · a, b", "try --id=a",
                       "itl questions impact intact --inventory FILE", "Looking for roles?"):
            self.assertIn(phrase, out.getvalue())

    def test_origin_and_record_impact_focus_after_full_replay_without_reopening_hidden_values(self):
        from itl_support import Projection, Study
        p = Projection()
        p.evidence("a", "page 1", "A", origin="book")
        p.evidence("copy", "page 2", "A", origin="book")
        p.evidence("hidden", "private", "secret", origin="archive")
        p.evidence("b", "page 4", "B", origin="reader")
        p.case("first", "plan", {"marks": ["a", "copy", "hidden"]})
        p.case("other", "plan", {"marks": ["a", "b"]})
        path = self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="marks",
                    title="Which mark?", examples=[], assumptions="One reader, no dissent.",
                    rule=dict(type="agreement", minimum=1))
        self.put("projects/one/questions/marks.json", encode(spec))
        saved = self.ask("ask", "one/marks", "--without-origin", "archive", "--withdraw-each", "--save", "view")
        cmd = ("questions", "impact")
        grouped = self.ask(*cmd, "view", "--by-origin")
        study = Study(p.ledger, spec)
        self.assertEqual(grouped["origin_impact"], study.origin_impact(without_origin=["archive"]))
        self.assertEqual(grouped["origin_impact_sha256"], pin(encode(grouped["origin_impact"])))
        self.manifest.unlink()
        packet = self.ws.answer("view")
        outside = (*cmd, "--file", str(packet), "--inventory", str(path))
        case = (*outside, "--case", "first", "--pin", saved["saved"]["sha256"])
        whole = self.ask(*case, "--by-origin")
        single = self.ask(*case)
        self.assertEqual(whole["origin_impact"], study.origin_impact(case="first", without_origin=["archive"]))
        self.assertEqual(single["impact"]["counts"], {"retained": 2})
        for r in (whole, single):
            self.assertEqual(r["total"], 2)
            self.assertEqual(list(r["cases"]), ["first"])
            self.assertEqual(list(r["citations"]), ["a", "copy"])
            self.assertEqual(r["withheld_origins"], ["archive"])
            for value in ("private", "secret", "page 4"):
                self.assertNotIn(value, str(r))
        with redirect_stdout(StringIO()) as out:
            for r in (saved, whole, single, grouped):
                cli.show(r)
        self.assertIn("itl questions impact view --by-origin", out.getvalue())
        for text in ("Most losses 1", "Without origin book", "Same change alone · none", "page 2",
                     "Without copy · retained", "conflict was hidden"):
            self.assertIn(text, out.getvalue())
        with self.assertRaisesRegex(ValueError, "choose --id"):
            self.ask(*case, "--id", "a")
        with self.assertRaisesRegex(ValueError, "case outside"):
            self.ask(*outside, "--pin", saved["saved"]["sha256"], "--case", "a", "--by-origin")
        bad = json.loads(packet.read_bytes())
        bad["report"]["results"][0]["cases"]["other"]["state"] = "covered"
        packet.write_bytes(encode(bad) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*outside, "--pin", pin(packet.read_bytes()), "--case", "first", "--by-origin")

    def test_impact_replays_a_restricted_answer_and_counts_records_separately_from_cases(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("hidden", "not shown", "A", origin="archive")
        p.evidence("shared", "page 1", "B", origin="ledger")
        p.evidence("other", "page 2", "A", origin="ledger")
        p.evidence("unused", "page 3", "A")
        p.evidence("blank", "page 4", gap="illegible")
        p.case("solo", "plan", {"marks": ["hidden", "shared", "absent"]})
        p.case("dispute", "plan", {"marks": ["shared", "other", "hidden"]})
        p.case("again", "plan", {"marks": ["shared", "blank"]})
        path = self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="marks",
                    title="Which mark?", examples=[], assumptions="One reader, no dissent.",
                    rule=dict(type="agreement", minimum=1))
        declaration = self.put("projects/one/questions/marks.json", encode(spec))
        ask = ("ask", "one/marks", "--without-origin", "archive")
        saved = self.ask(*ask, "--save", "first")
        swept = self.ask(*ask, "--withdraw-each", "--save", "sweep")
        self.ask("ask", "one/marks", "--save", "intact")
        comparison = ("questions", "compare", "intact", "first")
        delta = self.ask(*comparison, "--withdraw-each")
        self.assertEqual([a["saved_impact"] for a in delta["answers"]], [False, False])
        by_view = delta["comparison"]["impact"]["by_view"]
        self.assertEqual((by_view["paired"], by_view["unchanged"]), (4, 2))
        self.assertEqual(by_view["left"]["with_gain"], 2)
        changed = self.ask(*comparison, "--id", "shared")
        self.assertEqual(changed, self.ask(*comparison, "--withdraw-each", "--id", "shared"))
        with self.assertRaisesRegex(ValueError, "baseline"):
            self.ask(*comparison, "--withdraw-each", "--case", "solo")
        solo = changed["trial"]["cases"][0]["readings"]
        self.assertEqual([r["after"]["change"] for r in solo], ["gained", "lost"])
        missing = self.ask(*comparison, "--id", "hidden")
        self.assertIsNone(missing["trial"]["cases"][0]["readings"][1]["after"])
        self.assertEqual([m["case"] for m in by_view["unpaired"]], ["solo", "dispute"])
        with redirect_stdout(StringIO()) as output:
            cli.show(delta)
            cli.show(changed)
            cli.show(missing)
        for part in ("unpaired 2", "untested in this view", "shared · solo · gained → lost"):
            self.assertIn(part, output.getvalue())
        cmd = ("questions", "impact")
        declaration.unlink()
        local = self.ask(*cmd, "first")
        self.assertEqual(local["summary"], dict(records=2, memberships=4, with_loss=1, with_gain=2,
                                                transitions={"lost": 2, "gained": 2}))
        self.assertEqual(local["leaders"], dict(lost=dict(maximum=2, records=["shared"]),
                                                gained=dict(maximum=1, records=["shared", "other"])))
        self.assertEqual(local["impact"], swept["results"][0]["impact"])
        self.assertEqual(local["impact"], self.ask(*cmd, "sweep")["impact"])
        self.assertNotIn("not shown", str(local))
        self.assertEqual(local["view_sha256"], saved["results"][0]["view_sha256"])
        self.assertEqual(local["impact_sha256"], pin(encode(local["impact"])))
        self.manifest.unlink()
        packet = self.ws.answer("first")
        raw = packet.read_bytes()
        received = (*cmd, "--file", str(packet), "--inventory", str(path))
        with self.assertRaisesRegex(ValueError, "pin"):
            self.ask(*received)
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*received, "--pin", "0" * 64)
        args = (*received, "--pin", saved["saved"]["sha256"])
        with patch.object(cli.Study, "_impact", side_effect=AssertionError):
            record = self.ask(*args, "--id", "shared")
        self.assertEqual([m["change"] for m in record["matches"]], ["lost", "gained", "lost"])
        self.assertEqual(record["withheld_count"], 1)
        self.assertEqual(set(record["citations"]), {"shared", "other"})
        self.assertEqual(record["gap_sources"], {"blank": "page 4"})
        for key, gap in (("hidden", "withheld"), ("blank", "illegible"), ("absent", "absent")):
            match = self.ask(*args, "--id", key)["matches"][0]
            self.assertEqual(match["gap"], gap)
            self.assertNotIn("without", match)
        self.assertEqual(self.ask(*args, "--id", "unused")["matches"], [])
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            self.ask(*args, "--id", "unknown")
        with redirect_stdout(StringIO()) as text:
            for report in (local, swept, record):
                cli.show(report)
        for part in ("Still withheld", "archive", "at least one answer 1", "gain 2", "page 1", "hides a disagreement",
                     "itl questions impact first --id=shared", "Most gains from one record 1 · 2 records tied"):
            self.assertIn(part, text.getvalue())
        self.assertNotIn("not shown", text.getvalue())
        self.assertEqual(packet.read_bytes(), raw)
        forged = json.loads(raw)
        forged["report"]["results"][0]["cases"]["solo"]["value"] = "A"
        packet.write_bytes(encode(forged) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*received, "--pin", pin(packet.read_bytes()), "--id", "shared")

    def test_where_replays_saved_settings_and_rejects_mixing_scopes_or_tampering(self):
        saved = self.ask("ask", "one/review", "--measure", "seen", "--source", "item", "--via", "z",
                         "--save", "prior")
        self.put("projects/one/questions/review.json", b"broken")
        local = ("questions", "where", "item", "--answer", "prior")
        with patch.object(Ledger, "source_paths", autospec=True, side_effect=Ledger.source_paths) as route:
            result = self.ask(*local)
        self.assertEqual(route.call_count, 1)
        self.assertEqual(result["answer"]["verified"]["result_sha256"], saved["results"][0]["result_sha256"])
        self.assertFalse(result["answer"]["verified"]["pinned"])
        study, = result["lookup"]["studies"].values()
        self.assertEqual(study["measure"], "seen")
        self.assertEqual(study["declared_routes"], {"source": "item", "via": "z"})
        self.assertEqual([m["declared_path"] for m in study["matches"]], ["through_only", "bypass_only"])
        self.assertEqual([m["pairs"][0]["state"] for m in study["matches"]], ["same", "same"])
        with redirect_stdout(StringIO()) as output:
            cli.show(result)
        self.assertNotIn("itl ask", output.getvalue())
        self.assertIn("challenge prior --template --case=B", output.getvalue())
        for flags in (("--question", "one/review"), ("--at", "x"), ("--input", "default")):
            with self.assertRaisesRegex(ValueError, "fixes the input"):
                self.ask(*local, *flags)
        for flag in ("--pin", "--inventory"):
            with self.assertRaisesRegex(ValueError, "--answer"):
                self.ask("questions", "where", "item", "--project", "one", flag, "x")

        packet = self.ws.answer("prior")
        self.manifest.unlink()
        inventory = self.root / "projects/one/fixtures/data.jsonl"
        with redirect_stdout(StringIO()) as output:
            cli.show(self.ask(*local, "--pin", saved["saved"]["sha256"], "--inventory", str(inventory)))
        self.assertIn("challenge prior --pin SHA256 --inventory FILE --template", output.getvalue())
        self.assertIn("compare EARLIER prior --right-pin SHA256 --right-inventory FILE", output.getvalue())
        received = ("questions", "where", "item", "--file", str(packet), "--inventory", str(inventory))
        with self.assertRaisesRegex(ValueError, "pin"):
            self.ask(*received)
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*received, "--pin", "0" * 64)
        flags = (*received, "--pin", saved["saved"]["sha256"])
        checked = self.ask(*flags)
        self.assertTrue(checked["answer"]["verified"]["pinned"])
        self.assertEqual(checked["lookup"], result["lookup"])
        inventory.write_bytes(Ledger().export())
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*flags)
        inventory.write_bytes(self.h.export())
        forged = json.loads(packet.read_bytes())
        forged["report"]["results"][0]["cases"]["B"]["a"][0]["value"] = False
        packet.write_bytes(encode(forged) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*received, "--pin", pin(packet.read_bytes()))

    def test_where_uses_only_the_chosen_inventory_and_resolves_the_same_defaults_as_ask(self):
        self.manifest.write_text(self.config + '[projects.one.defaults]\nmeasure="seen"\n'
            '[projects.one.inputs.other]\nsource="secret"\nsha256="' + '0' * 64 + '"\n')
        spec = json.loads(encode(PAIRS))
        del spec["question"]["measure"]
        self.put("questions/pair.json", encode(spec))
        self.put("projects/one/questions/extra.json", encode(dict(spec, input="other")))
        self.put("projects/one/questions/bad.json", encode(dict(spec, routes={"source": "missing"})))
        self.put("projects/two/questions/broken.json", b"invalid")
        cmd = ("questions", "where", "item", "--project", "one")
        with patch.object(cli, "inventory", wraps=cli.inventory) as read, patch.object(Ledger, "local", side_effect=AssertionError):
            result = self.ask(*cmd)
            self.assertEqual(read.call_count, 1)
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("one/bad", result["errors"][0])
        self.assertEqual(result["skipped"], {"one/extra": "input other"})
        studies = result["lookup"]["studies"]
        self.assertEqual(list(studies), ["global/pair", "one/review"])
        self.assertEqual(studies["global/pair"]["measure"], self.ask("ask", "global/pair", "--project", "one")["results"][0]["measure"])
        self.assertEqual(studies["global/pair"]["matches"][0]["pairs"][0]["state"], "same")
        self.assertEqual(studies["one/review"]["matches"][0]["pairs"][0]["state"], "changed")
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            cli.show(result)
        self.assertIn("item → z", out.getvalue())
        self.assertIn("one/bad", err.getvalue())
        result = self.ask(*cmd, "--question", "one/extra")
        self.assertEqual(list(result["lookup"]["studies"]), ["one/extra"])
        self.assertEqual(result["scope"]["input"], "default")
        self.assertEqual(result["lookup"]["studies"]["one/extra"]["input"], "other")
        with self.assertRaisesRegex(ValueError, "bind"):
            self.ask(*cmd, "--input", "other")
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            self.ask("questions", "where", "typo", "--project", "one")
        with self.assertRaisesRegex(ValueError, "requires --local"):
            self.ask(*cmd, "--at", "a" * 64)
        self.put("projects/one/fixtures/data.jsonl", Ledger().export())
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.ask(*cmd)

    def test_local_lookup_never_rebinds_an_unknown_id_or_reads_project_studies(self):
        with redirect_stdout(StringIO()):
            self.ask("init", "--history")
        self.ws.binary = "/installed/itl"
        self.put("projects/one/questions/broken.json", b"invalid")
        key = "a" * 32
        data = encode(dict(schema="itl-inference-questions/v1", first="1" * 64, revision="b" * 64, opaque=0,
                           records=[dict(id=key, context=[], files=[], outcome=None, gap=False)]))
        with patch("subprocess.check_output", return_value=data):
            args = ("--local", "--at", "b" * 64)
            with self.assertRaisesRegex(ValueError, "unknown observation.*" + key):
                self.ask("questions", "where", key[:-1] + "1", *args)
            report = self.ask("questions", "where", key, *args)
            self.assertFalse(report["errors"])
            self.assertIn("no choice", report["skipped"]["global/picks"])
            self.assertEqual(report["lookup"]["studies"]["global/outcomes"]["matches"][0]["state"], "unresolved")
            self.assertFalse(self.ws.journal.parent.exists())
            with self.assertRaisesRegex(ValueError, "cannot select"):
                self.ask("questions", "where", key, *args, "--input", "default")

    def test_challenge_saves_full_draft_at_the_old_input_and_withdrawal(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("one", "hidden-source", "yes", origin="A")
        p.evidence("two", "line 2", "no", origin="B")
        p.evidence("three", "line 3", "no", origin="C")
        p.case("x", "plan", {"votes": ["one", "two", "three"]})
        p.case("y", "plan", {"votes": ["two"]})
        old = self.put("projects/one/fixtures/past.jsonl", p.ledger.export())
        self.manifest.write_text(self.config + '[projects.one.inputs.past]\nfixture="past.jsonl"\n'
                                 f'sha256="{p.ledger.revision}"\n')
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="votes",
                    title="Any agreement?", examples=[], assumptions="One origin",
                    rule=dict(type="agreement", minimum=1))
        self.put("projects/one/questions/votes.json", encode(spec))
        saved = self.ask("ask", "one/votes", "--input", "past", "--without-origin", "A",
                         "--withdraw-each", "--save", "original")
        original = saved["saved"]["sha256"]
        draft = self.ask("questions", "resume", "original", "--as", "global/all", "--draft", "trial")
        path = Path(draft["created"])
        path.write_bytes(encode(dict(spec, rule=dict(type="all"), title="Complete?")))
        self.manifest.unlink()
        cmd = ("questions", "challenge", "original", "--pin", original, "--draft", "global/all", "trial",
               "--inventory", str(old))
        preview = self.ask(*cmd, "--case", "x")
        self.assertNotIn("saved", preview)
        with patch.object(cli, "settings", side_effect=AssertionError):
            full = self.ask(*cmd, "--id", "two", "--save", "alternative")
        focus = cli.focused_challenge(full)
        self.assertEqual(focus["saved"], full["saved"])
        self.assertNotIn("cases", focus["proposal"])
        self.assertEqual(focus["proposal"]["withheld_count"], 1)
        self.assertEqual(full["proposal"], preview["proposal"])
        packet = self.ws.answer("alternative")
        self.assertEqual(packet.stat().st_mode & 0o077, 0)
        self.assertNotIn(b"hidden-source", packet.read_bytes())
        self.assertNotIn(str(old), packet.read_text())
        with self.assertRaises(FileExistsError):
            self.ask(*cmd, "--save", "original")
        with self.assertRaisesRegex(ValueError, "case outside"):
            self.ask(*cmd, "--case", "unknown", "--save", "missing")
        self.assertFalse(self.ws.answer("missing").exists())
        path.unlink()
        pair = self.ask("questions", "compare", "alternative", "original",
                        "--left-inventory", str(old), "--right-inventory", str(old))
        with redirect_stdout(StringIO()) as text:
            cli.show(full)
            cli.show(pair)
        self.assertIn("alternative · challenge reference matches original", text.getvalue())
        self.assertEqual(pin(self.ws.answer("original").read_bytes()), original)
        self.ws.answer("original").unlink()
        heading, = self.ask("questions", "private")["answers"]
        self.assertEqual(heading["draft_status"], "unavailable")
        self.assertEqual(heading["challenge_sha256"], original)
        again = self.ask("questions", "verify", "alternative", "--pin", focus["saved"]["sha256"],
                         "--inventory", str(old), "--show")
        row, = again["report"]["results"]
        self.assertEqual(row["input"], "past")
        self.assertEqual(row["arguments"], dict(without_origin=["A"], withdraw_each=True))
        self.assertEqual(row["cases"]["x"]["state"], "incomplete")
        self.assertEqual(row["cases"]["y"]["state"], "covered")
        self.assertEqual(row["impact"], full["proposal"]["impact"])
        self.assertEqual(again["verification"]["challenge_sha256"], original)

    def test_received_challenge_uses_only_the_named_private_draft_after_replay(self):
        saved = self.ask("ask", "one/review", "--measure", "seen", "--source", "item", "--save", "study")
        with redirect_stdout(StringIO()):
            self.ask("questions", "copy", "one/review", "trial")
        draft = self.ws.draft("one/review", "trial")
        archive = self.root / "projects/one/fixtures/data.jsonl"
        cmd = ("questions", "challenge", "--file", str(self.ws.answer("study")), "--inventory", str(archive),
               "--save", "alternative")
        target = ("--draft", "one/review", "trial")
        expected = ("--pin", saved["saved"]["sha256"])
        with patch.object(Workspace, "draft", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                self.ask(*cmd, *target, "--pin", "0" * 64)
            with self.assertRaisesRegex(ValueError, "mismatched question target"):
                self.ask(*cmd, *expected, "--draft", "two/review", "trial")
            with self.assertRaisesRegex(ValueError, "use --save with --draft"):
                self.ask(*cmd, *expected, "--with", str(draft))
            archive.write_bytes(Ledger().export())
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                self.ask(*cmd, *target, *expected)
            archive.write_bytes(self.h.export())
        draft.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "owner-only"):
            self.ask(*cmd, *target, *expected)
        self.assertFalse(self.ws.answer("alternative").exists())
        draft.chmod(0o600)
        self.manifest.unlink()
        report = self.ask(*cmd, *target, *expected, "--case", "B")
        hint = "itl questions compare --left-file ANSWER alternative --left-pin SHA256 --left-inventory FILE --right-inventory FILE"
        with redirect_stdout(StringIO()) as text:
            cli.show(report)
        self.assertIn(hint + " --roster", text.getvalue())
        grouped = self.ask(*cmd[:-1], "grouped", *target, *expected, "--roster")
        with redirect_stdout(StringIO()) as text:
            cli.show(grouped)
        self.assertIn(hint.replace("alternative", "grouped") + " --members N", text.getvalue())
        self.assertNotIn("Replace --roster", text.getvalue())
        self.assertNotIn(str(archive), text.getvalue())
        self.assertNotIn(str(self.ws.answer("study")), text.getvalue())
        self.assertEqual(report["proposal"], cli.calculate(self.h, PAIRS, {"measure": "answer"}))
        self.assertNotIn("routes", report["proposal"])
        path = self.ws.answer("alternative")
        self.ws.journal = None
        result = self.ask("questions", "verify", "--file", str(path), "--inventory", str(archive),
                          "--pin", report["saved"]["sha256"], "--show")
        self.assertEqual(result["report"]["results"][0]["origins"], dict(measure="draft", input="challenge"))
        self.assertEqual(result["verification"]["result_sha256"], report["proposal"]["result_sha256"])

    def test_challenge_keeps_overrides_editable_after_checkout_and_defaults_disappear(self):
        spec = dict(PAIRS, routes=dict(source="item", exclude_labels=[]))
        self.put("projects/one/questions/review.json", encode(spec))
        saved = self.ask("ask", "one/review", "--measure", "seen", "--via", "z", "--save", "past")
        self.manifest.unlink()
        packet = self.ws.answer("past")
        evidence = self.root / "projects/one/fixtures/data.jsonl"
        cmd = ("questions", "challenge", "--file", str(packet), "--pin", saved["saved"]["sha256"],
               "--inventory", str(evidence))
        self.ws.journal = None
        with redirect_stdout(StringIO()) as text, redirect_stderr(StringIO()) as hint:
            self.ask(*cmd, "--template")
        self.assertIn("question.measure", hint.getvalue())
        template = json.loads(text.getvalue())
        self.assertEqual(template, dict(spec, question=dict(PAIRS["question"], measure="seen"),
                                        routes=dict(source="item", via="z", exclude_labels=[])))
        template["question"]["measure"] = "answer"
        template["routes"]["exclude_labels"] = ["data"]
        proposal = self.put("temporary.json", encode(template))
        report = self.ask(*cmd, "--with", str(proposal), "--case", "B")
        actual = report["proposal"]
        self.assertEqual(actual, cli.calculate(self.h, template, {"measure": "answer"}))
        self.assertEqual(report["comparison"]["pairs"][0]["became_different"], ["B"])
        self.assertEqual(report["comparison"]["routes"]["reclassified"]["a"], ["bypass_only", "neither"])
        self.assertEqual(report["answers"][1]["sources"], {"z": "test", "a": "test"})
        with redirect_stdout(StringIO()) as text:
            cli.show(report)
        for part in ("Left question · seen", "Right question · answer", "Fixed input default", "Agreement → disagreement"):
            self.assertIn(part, text.getvalue())
        self.assertEqual(pin(packet.read_bytes()), saved["saved"]["sha256"])
        with self.assertRaisesRegex(ValueError, "case outside both"):
            self.ask(*cmd, "--with", str(proposal), "--case", "other")

    def test_challenge_replays_first_and_never_resolves_a_proposed_binding(self):
        spec = dict(schema="itl-frequency/v1", operation="frequency", title="Expected?", input="default",
                    question=dict(kind="vote", by=["user"], where=dict(phase="z"), measure="answer"),
                    expected=["no"], assumptions="A single no.", examples=[], roster=["B", "absent"])
        self.put("projects/one/questions/read.json", encode(spec))
        saved = self.ask("ask", "one/read", "--save", "prior")
        proposal = self.put("new.json", encode(dict(spec, expected=["yes"], input="not-bound")))
        cmd = ("questions", "challenge", "prior", "--with", str(proposal))
        with patch.object(Ledger, "readings", autospec=True, side_effect=Ledger.readings) as scan:
            trial = self.ask(*cmd)
        self.assertEqual(scan.call_count, 1)
        self.assertEqual(trial["comparison"]["flagged"], ["B"])
        self.assertEqual(trial["proposal"]["unresolved_ids"], ["absent"])
        self.assertEqual(trial["proposal"]["revision"], self.h.revision)
        self.assertNotIn("verified", trial["answers"][1])
        with redirect_stdout(StringIO()) as text:
            cli.show(trial)
        for part in ("Ignoring proposed catalog input not-bound", "Unresolved under proposal 1 · absent",
                     "B · expected", "became unexpected 1"):
            self.assertIn(part, text.getvalue())
        proposal.write_bytes(encode(dict(spec, run="anything.py")))
        with self.assertRaisesRegex(ValueError, "frequency declaration"):
            self.ask(*cmd)
        proposal.unlink()
        proposal.symlink_to(self.root / "projects/one/questions/read.json")
        with self.assertRaises(OSError):
            self.ask(*cmd)
        with self.assertRaisesRegex(ValueError, "answer pin mismatch"):
            self.ask(*cmd, "--pin", "0" * 64)
        answer = self.ws.answer("prior")
        packet = json.loads(answer.read_bytes())
        packet["report"]["results"][0]["counts"]["expected"] = 4
        answer.write_bytes(encode(packet) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*cmd, "--pin", pin(answer.read_bytes()))
        with self.assertRaisesRegex(ValueError, "answer pin mismatch"):
            self.ask("questions", "challenge", "prior", "--pin", saved["saved"]["sha256"], "--template")

    def test_challenge_cites_only_visible_ballots_and_explains_an_unchanged_rule(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("one", "withheld-source", "yes")
        p.evidence("two", "row2", "no")
        p.evidence("three", "row3", "no")
        p.case("sample", "schedule", {"votes": ["one", "two", "three"]})
        self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="votes",
                    title="Complete?", examples=["sample"], assumptions="All ballots", rule={"type": "all"})
        path = self.put("projects/one/questions/votes.json", encode(spec))
        self.ask("ask", "one/votes", "--without", "one", "--save", "hidden")
        self.ask("ask", "one/votes", "--withdraw-each", "--save", "sweep")
        trial = ("questions", "challenge", "hidden", "--case", "sample")
        with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as hint:
            self.ask(*trial, "--template")
        self.assertEqual(json.loads(output.getvalue()), spec)
        self.assertIn('two · "no" · row2', hint.getvalue())
        self.assertNotIn("withheld-source", hint.getvalue())
        path.write_bytes(encode(dict(spec, title="Winner?")))
        result = self.ask(*trial, "--with", str(path))
        self.assertFalse(result["edits"]["calculation_fields"])
        with redirect_stdout(StringIO()) as output:
            cli.show(result)
        self.assertIn("Same calculation", output.getvalue())
        self.assertNotIn("withheld-source", output.getvalue())
        rule = dict(type="threshold", choices=["yes", "no"], outcomes=["A", "B"], minimum=2)
        path.write_bytes(encode(dict(spec, title="Winner?", rule=rule)))
        report = self.ask(*trial, "--with", str(path))
        focus = cli.focused_challenge(report)
        self.assertEqual(focus["case"]["after"]["value"], "B")
        self.assertEqual(focus["answers"][1]["threshold"], dict(choice="yes", lower=0, upper=1, minimum=2, met=False))
        self.assertEqual(focus["proposal"]["view"]["without"], ["one"])
        self.assertEqual(focus["proposal"]["result_sha256"], report["proposal"]["result_sha256"])
        self.assertNotIn("cases", focus["proposal"])
        self.assertNotIn(b"withheld-source", encode(report))
        with redirect_stdout(StringIO()) as output:
            for args in ((), ("--show",), ("--case", "sample")):
                self.assertEqual(cli.main(self.ws.root, self.ws.journal, {}, ("questions", "verify", "hidden", *args)), 0)
        self.assertNotIn("--by-origin", output.getvalue())
        self.assertIn("itl questions impact hidden --case=sample", output.getvalue())
        withdrawal = self.ask("questions", "challenge", "sweep", "--with", str(path), "--id", "one")
        pair, = cli.focused_challenge(withdrawal)["trial"]["cases"]
        self.assertEqual([r["after"]["state"] for r in pair["readings"]], ["incomplete", "determined"])

    def test_cross_replays_received_answers_without_loading_a_changed_checkout(self):
        spec = dict(schema="itl-frequency/v1", operation="frequency", title="Expected?", input="default",
                    question=dict(kind="vote", by=["user"], where=dict(phase="z"), measure="answer"),
                    expected=["no"], assumptions="A single no.", examples=[])
        question = self.put("projects/one/questions/read.json", encode(spec))
        cmd = ("ask", "one/read")
        left = self.ask(*cmd, "--save", "before")
        question.write_bytes(encode(dict(spec, expected=["yes"])))
        right = self.ask(*cmd, "--save", "after")
        path = self.root / "projects/one/fixtures/data.jsonl"
        self.manifest.unlink()
        question.unlink()
        first, second = self.ws.answer("before"), self.ws.answer("after")
        self.ws.journal = None
        base = ("questions", "compare", "--cross", "--case", "B", "--left-file", str(first),
                "--right-file", str(second), "--left-inventory", str(path), "--right-inventory", str(path),
                "--right-pin", right["saved"]["sha256"], "--left-pin")
        with patch.object(Ledger, "readings", autospec=True, side_effect=Ledger.readings) as scan:
            report = self.ask(*base, left["saved"]["sha256"])
        self.assertEqual(scan.call_count, 1)  # one inventory and measure, two different expectations
        self.assertTrue(all(a["verified"]["pinned"] for a in report["answers"]))
        self.assertEqual(report["crossed"]["tables"][0]["by_question"], [["B"], ["B"]])
        with redirect_stdout(StringIO()) as text:
            cli.show(report)
        for snippet in ("Switch question on right evidence 1", "unexpected", "expected", "z · test"):
            self.assertIn(snippet, text.getvalue())
        with self.assertRaisesRegex(ValueError, "answer pin mismatch"):
            self.ask(*base, "0" * 64)
        packet = json.loads(first.read_bytes())
        packet["report"]["results"][0]["counts"]["unexpected"] = 1
        first.write_bytes(encode(packet) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*base, pin(first.read_bytes()))

    def test_saved_route_comparison_replays_the_whole_roster_and_expands_one_case(self):
        cmd = ("ask", "one/review", "--source", "item", "--via", "z")
        first = self.ask(*cmd, "--case", "B", "--save", "both")
        self.assertEqual(first["results"][0]["routes"]["counts"], dict(through_only=1, bypass_only=1))
        path = self.put("projects/one/questions/review.json", encode(
            dict(PAIRS, routes=dict(source="item", via="z", exclude_labels=["data"]))))
        self.ask("ask", "one/review", "--save", "neither")
        path.unlink()
        before = self.ask("questions", "verify", "both", "--pin", first["saved"]["sha256"], "--show")
        self.assertEqual(before["report"]["results"], first["results"])
        report = self.ask("questions", "compare", "both", "neither", "--case", "B")
        self.assertEqual(report["comparison"]["routes"]["reclassified"],
                         dict(z=["through_only", "neither"], a=["bypass_only", "neither"]))
        self.assertEqual(report["answers"][0]["paths"]["records"][0]["paths"]["through"][0]["position"], 0)
        text = StringIO()
        with redirect_stdout(text):
            cli.show(first)
            cli.show(report)
        for part in ("item → z", "item → a", "link[0] from item data", "route class changed 2"):
            self.assertIn(part, text.getvalue())
        packet = json.loads(self.ws.answer("both").read_bytes())
        packet["report"]["results"][0]["routes"]["nodes"]["a"]["bypass"]["position"] = 1
        self.ws.answer("both").write_bytes(encode(packet) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask("questions", "verify", "both")
        with self.assertRaisesRegex(ValueError, "requires --source"):
            self.ask("ask", "two/review", "--via", "item")
        with self.assertRaisesRegex(ValueError, "only frequency"):
            self.ask("ask", "global/count", "--project", "two", "--source", "item")
        result = self.ask("ask", "two/review", "--source", "absent", "--save", "bad")
        self.assertEqual(result["results"][0]["status"], "error")
        self.assertFalse(self.ws.answer("bad").exists())

    def test_history_starters_respect_existing_questions_and_never_read_a_journal(self):
        existing = self.root / "questions/trace.json"
        with patch.object(Ledger, "local", side_effect=AssertionError), redirect_stdout(StringIO()):
            self.put("questions/picks.json", encode(COUNT))
            with self.assertRaisesRegex(ValueError, "conflict at .itl/questions/picks.json"):
                self.ask("init", "--history")
            self.assertFalse((self.root / "questions/outcomes.json").exists())
            (self.root / "questions/picks.json").unlink()
            self.ask("init", "--history")
            self.ask("init", "--history")
            self.assertEqual(self.manifest.read_text(), self.config)
            self.assertEqual(existing.read_bytes(), encode(TRACE))
            listing = self.ask("questions", "inspect")
            self.assertFalse(listing["errors"])
            self.assertEqual(listing["projects"], ["one", "two"])
            self.assertEqual(len(self.ask("ask", "global/count", "--all")["results"]), 2)
            for args in (["one/review", "--local"], ["global/count", "--local", "--input", "default"],
                         ["global/count", "--project", "two", "--at", "a" * 64]):
                with self.assertRaises(ValueError):
                    self.ask("ask", *args)
            self.assertFalse(self.ws.journal.parent.exists())

    def test_journal_pins_replay_from_retained_inventory_or_explicit_source_only(self):
        with redirect_stdout(StringIO()):
            self.ask("init", "--history")
        self.ws.binary = "/installed/itl"
        cmd = ("ask", "global/outcomes", "--local")

        def journal(first, outcome, head="b"):
            return encode(dict(schema="itl-inference-questions/v1", first=first * 64,
                               revision=head * 64, opaque=0, records=[
                                   dict(id="one", context=[], files=[], outcome=outcome, gap=False),
                                   dict(id="two", context=["one"], files=[], outcome=None, gap=False)]))

        data = journal("a", {"Exit": 1})
        with patch("subprocess.check_output", return_value=data) as call:
            saved = self.ask(*cmd, "--save", "prior", "--at", "b" * 64)
            call.assert_called_once_with([self.ws.binary, "inference", "--json", "--questions",
                                          "--at", "b" * 64], cwd=self.ws.root)
            self.ask(*cmd, "--save", "same")
        row, = saved["results"]
        self.assertEqual(row["checks"]["inventory"], "pin computed")
        self.assertEqual(row["cases"]["two"]["reason"], "completion not recorded")
        self.assertEqual(row["unexpected_ids"], ["one"])
        path = self.ws.projection(row["revision"])
        self.assertEqual([path], list(path.parent.iterdir()))
        self.assertEqual(path.stat().st_mode & 0o077, 0)
        verify = ("questions", "verify", "prior", "--pin", saved["saved"]["sha256"])
        with patch("subprocess.check_output", return_value=journal("d", {"Exit": 0}, head="c")):
            self.ask(*cmd, "--save", "different")
        with patch("subprocess.check_output", side_effect=AssertionError):
            self.assertEqual(self.ask(*verify)["checks"]["original_source"], "unchecked")
            lookup = self.ask("questions", "where", "one", "--answer", "prior")
            self.assertEqual(lookup["scope"]["source_id"], "b" * 64)
            self.assertEqual(lookup["lookup"]["revision"], row["revision"])
            resumed = self.ask("questions", "resume", "prior", "--draft", "copy")
            self.assertTrue(resumed["journal"])
            self.assertEqual(self.ask("questions", "private")["answers"][1]["journal_head"], "b" * 64)
            with self.assertRaisesRegex(ValueError, "different journal origins"):
                self.ask("questions", "compare", "prior", "different")
            with self.assertRaisesRegex(ValueError, "different journal origins"):
                self.ask("questions", "compare", "prior", "different", "--cross")
            other = ("questions", "verify", "--file", str(self.ws.answer("prior")),
                     "--pin", saved["saved"]["sha256"])
            with self.assertRaisesRegex(ValueError, "--inventory"):
                self.ask(*other)
            self.assertEqual(self.ask(*other, "--inventory", str(path))["revision"], row["revision"])
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                self.ask(*verify, "--inventory", str(self.root / "projects/one/fixtures/data.jsonl"))
            original = path.read_bytes()
            path.write_bytes(self.h.export())
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                self.ask(*verify)
        with patch("subprocess.check_output", return_value=data):
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                self.ask(*cmd, "--save", "conflict")
            self.assertFalse(self.ws.answer("conflict").exists())
            self.assertEqual(path.read_bytes(), self.h.export())
            path.unlink()
            self.assertEqual(self.ask(*verify, "--local")["journal_head"], row["source_id"])
            with self.assertRaisesRegex(ValueError, "missing private"):
                self.ask(*verify)
        with patch("subprocess.check_output", return_value=journal("a", {"Exit": 0})):
            with self.assertRaisesRegex(ValueError, "projection pin mismatch"):
                self.ask(*verify, "--local")
        path.write_bytes(original)
        path.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "owner-only"):
            self.ask(*verify)

    def test_inert_listing_keeps_valid_entries_and_diagnoses_invalid_neighbors(self):
        self.put("projects/one/python/check.py", b"raise AssertionError()")
        self.put("projects/three/questions/hidden.json", b'{}')
        self.put("questions/review.json", encode(TRACE))
        self.put("questions/UP.json", encode(COUNT))
        self.put("questions/double.json", b'{"title":"first","title":"last"}')
        self.put("questions/version.json", encode(dict(TRACE, schema="future")))
        (self.root / "questions/out.json").symlink_to(self.manifest)
        with patch.object(cli, "inventory", side_effect=AssertionError):
            report = self.ask("questions", "list", "--project", "one")
        self.assertEqual([r["id"] for r in report["catalog"]],
                         ["global/count", "global/review", "global/trace", "one/review"])
        self.assertEqual(list(report["inputs"]), ["one"])
        self.assertEqual(len(report["errors"]), 4)
        for name in ("UP", "double", "version", "out"):
            self.assertTrue(any(f".itl/questions/{name}.json" in line for line in report["errors"]))
        with self.assertRaisesRegex(ValueError, "global/review, one/review, two/review"):
            self.ask("ask", "review")
        # Text names a file by a path that opens from where the command runs. The report keeps the root's.
        below = self.root / "projects/one"
        with chdir(below), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
            cli.show(report, root=self.ws.root)
            cli.show(self.ask("ask", "one/review"), root=self.ws.root)
        named = [word for word in out.getvalue().split() if word.endswith((".json", ".jsonl", ".md"))]
        self.assertIn("questions/review.json", named)
        self.assertIn("../../questions/count.json", named)
        self.assertEqual([word for word in named if not (below / word).is_file()], [])
        self.assertEqual(report["catalog"][0]["file"], ".itl/questions/count.json")

    def test_invalid_manifest_and_redirection_are_refused_before_writes(self):
        for raw in ('[projects.global]', '[projects.Bad]', 'other = true', 'schema="again"',
                    '[projects.demo]\nfixture = "data.jsonl"',
                    '[projects.demo.inputs.extra]\nsha256 = "short"',
                    '[projects.demo.inputs.extra]\nunknown = true'):
            self.manifest.write_text('schema="itl-project/v1"\n' + raw)
            with self.assertRaises(ValueError, msg=raw):
                self.ask("init", "--history")
            self.assertFalse((self.root / "questions/outcomes.json").exists())
        self.root.rename(self.root.parent / "outside")
        self.root.symlink_to("outside", target_is_directory=True)
        with self.assertRaises(ValueError):
            self.ask("init", "--history")

    def test_failed_target_never_pools_or_discards_other_answers(self):
        cmd = ("ask", "global/count", "--all")
        a, b = self.ask(*cmd)["results"]
        self.assertEqual([a["project"], b["project"]], ["one", "two"])
        self.assertEqual(a["records"], len(self.h))
        for invalid in ("two.jsonl", "../escape.jsonl"):
            self.manifest.write_text(self.config.replace("data.jsonl", invalid, 1))
            good, bad = self.ask(*cmd)["results"]
            self.assertEqual(good, a)
            self.assertEqual(bad["status"], "error")
        self.manifest.write_text(self.config)
        fixture = self.root / "projects/two/fixtures/data.jsonl"
        fixture.write_bytes(b"changed")
        self.assertEqual(self.ask(*cmd)["results"][1]["status"], "error")
        fixture.unlink()
        fixture.symlink_to(self.root / "projects/one/fixtures/data.jsonl")
        self.assertEqual(self.ask(*cmd)["results"][1]["status"], "error")
        for flags in (["global/count"], ["global/trace", "--all", "--id", "a"], ["two/review", "--all"],
                      ["one/review", "--project", "two"], ["one/review", "--id", "x"]):
            with self.assertRaises(ValueError):
                self.ask("ask", *flags)

    def test_trace_does_not_require_a_comparison_or_private_state(self):
        for path in self.root.glob("projects/*/questions/review.json"):
            path.unlink()
        self.ws.journal = None
        row, = self.ask("ask", "global/trace", "--project", "one", "--id", "a", "--against", "z")["results"]
        self.assertEqual(row["path"], ["item", "a"])
        self.assertEqual(row["added_links"], [])
        self.assertEqual(row["origins"]["id"], "invocation")
        self.put("questions/refs.json", encode(dict(TRACE, operation="references")))
        old = self.h.revision
        for i in range(5):
            self.h.add(f"use{i}", "vote", "test", links=[("uses", "item", str(n)) for n in range(5)])
        self.put("projects/one/fixtures/data.jsonl", self.h.export())
        self.manifest.write_text(self.config.replace(old, self.h.revision))
        report = self.ask("ask", "global/refs", "--project", "one", "--id", "item")
        with redirect_stdout(StringIO()) as out:
            cli.show(report)
        lines = out.getvalue().splitlines()
        self.assertIn("27 links from 7 records", "\n".join(lines[:5]))
        self.assertIn("Showing 18 of 27 links. Use --json", out.getvalue())
        self.assertNotIn("use4", out.getvalue())
        self.assertLess(len(lines), 40)
        users, = report["results"]
        self.assertEqual(users["references"][-1]["matches"][-1]["position"], 4)
        with self.assertRaisesRegex(ValueError, "requires --id"):
            self.ask("ask", "global/refs", "--project", "one")

    def test_private_binding_is_explicit_and_checks_pin_and_worktree(self):
        self.manifest.write_text(f'schema="itl-project/v1"\n[projects.one]\nsource="sample"\nsha256="{self.h.revision}"')
        cmd = ("ask", "global/count", "--project", "one")
        self.assertEqual(self.ask("questions", "inspect")["inputs"]["one"]["binding"], "unbound")
        self.assertIn("no private binding", self.ask(*cmd)["results"][0]["error"])
        path = self.ws.root.parent / "confidential.jsonl"
        path.write_bytes(self.h.export())
        with redirect_stdout(StringIO()):
            self.ask("questions", "bind", "one", str(path))
        self.assertNotIn(str(path), json.dumps(self.ask("questions", "inspect")))
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "ok")
        replacement = path.with_name("new.jsonl")
        replacement.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            self.ask("questions", "bind", "one", str(replacement), "--replace")
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "ok")
        replacement.write_bytes(path.read_bytes())
        with self.assertRaises(FileExistsError):
            self.ask("questions", "bind", "one", str(replacement))
        binding = self.ws.binding("one")
        original = binding.read_bytes()
        config = dict(sha256=self.h.revision, source="sample")

        def interrupted(fd):
            self.assertGreater(os.fstat(fd).st_size, 0)  # buffer flushed before sync
            raise OSError("interrupted")

        with patch("itl_workspace.fsync", side_effect=interrupted):
            for project, replace in (("one", True), ("new", False)):
                with self.assertRaisesRegex(OSError, "interrupted"):
                    self.ws.bind(project, config, replacement, replace=replace)
        self.assertEqual(list(binding.parent.iterdir()), [binding])
        self.assertEqual(binding.read_bytes(), original)
        with redirect_stdout(StringIO()), patch("itl_workspace.fsync", wraps=os.fsync) as sync:
            self.ask("questions", "bind", "one", str(replacement), "--replace")
        self.assertEqual(sync.call_count, 2)
        path.unlink()
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "ok")
        replacement.write_bytes(b"changed")
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "error")
        self.ws.journal = self.ws.journal.with_name("other")
        self.assertIn("no private binding", self.ask(*cmd)["results"][0]["error"])

    def test_grouped_answers_keep_invocation_fields_across_detached_challenge(self):
        spec = dict(schema="itl-frequency/v1", operation="frequency", input="default", title="Check?",
                    question=dict(kind="vote", by=["user"], where=dict(phase="z"), measure="answer"),
                    context=["phase", "seen"], group_by=["seen"], roster=["B", "C"], expected=["yes"],
                    examples=[], assumptions="Expect yes.")
        path = self.put("questions/check.json", encode(spec))
        cmd = ("ask", "global/check", "--project", "one")
        self.assertEqual(self.ask(*cmd)["results"][0]["origins"]["group_by"], "definition")
        opted = (*cmd, "--group-by", "phase", "--group-by", "seen", "--source", "item")
        initial = self.ask(*opted, "--save", "before")
        row, = initial["results"]
        self.assertEqual(row["origins"]["group_by"], "invocation")
        self.assertEqual(row["breakdown"]["groups"][0]["key"], ["z", True])
        self.assertEqual(row["routes"]["counts"], {"reached": 1})
        with redirect_stdout(StringIO()) as text:
            cli.show(initial)
        for term in ('phase="z" · seen=true', '1/1 unexpected', 'Unassigned', 'C · no matching record'):
            self.assertIn(term, text.getvalue())
        self.assertTrue(self.ask("questions", "verify", "before", "--pin", initial["saved"]["sha256"])["pinned"])
        with self.assertRaisesRegex(ValueError, "only frequency"):
            self.ask("ask", "one/review", "--group-by", "seen")
        resumed = self.ask("questions", "resume", "before", "--draft", "edited")
        again = self.ask(*cmd, "--draft", "edited")["results"][0]
        self.assertEqual(again["breakdown"], row["breakdown"])
        self.assertEqual(again["routes"], row["routes"])
        saved = self.ws.answer("before")
        self.manifest.unlink()
        path.unlink()
        flags = ("questions", "challenge", "--file", str(saved), "--pin", initial["saved"]["sha256"],
                 "--inventory", str(self.root / "projects/one/fixtures/data.jsonl"))
        with redirect_stdout(StringIO()) as template, redirect_stderr(StringIO()):
            self.ask(*flags, "--template")
        change = json.loads(template.getvalue())
        self.assertEqual(change["group_by"], ["phase", "seen"])
        self.assertEqual(json.loads(Path(resumed["created"]).read_bytes()), change)
        # Folding the overrides into JSON changes the declaration pin,
        # even though it reproduces the same counts, memberships and paths.
        adopted = cli.calculate(self.h, change, {})
        self.assertNotEqual(adopted["policy_sha256"], row["policy_sha256"])
        for field in ("cases", "breakdown", "routes", "counts"):
            self.assertEqual(adopted[field], row[field])
        change["expected"] = ["no"]
        proposal = self.put("temporary.json", encode(change))
        challenge = self.ask(*flags, "--with", str(proposal))
        self.assertEqual(challenge["edits"]["calculation_fields"], ["expected"])
        self.assertIn("assumptions", challenge["edits"]["reminder"])
        with redirect_stdout(StringIO()) as text:
            cli.show(challenge)
        self.assertIn("1 reclassified · B", text.getvalue())
        self.assertIn("0/1 unexpected", text.getvalue())
        tampered = json.loads(saved.read_bytes())
        tampered["report"]["results"][0]["breakdown"]["groups"][0]["ids"].append("C")
        saved.write_bytes(encode(tampered) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask("questions", "verify", "before", *flags[-2:])

    def test_frequency_selection_and_private_expectations_replay_after_adoption(self):
        spec = dict(schema="itl-frequency/v1", operation="frequency", input="default", title="Check?",
                    question=dict(kind="vote", by=["user"], where=dict(phase="z"), measure="answer"),
                    context=["seen"], roster=["B", "C"], expected=["yes"], examples=[],
                    assumptions="One yes per user.")
        declaration = self.put("questions/check.json", encode(spec))
        cmd = ("ask", "global/check", "--project", "one")
        self.assertEqual([r["unexpected_ids"] for r in self.ask("ask", "global/check", "--all")["results"]],
                         [["B"], ["B"]])
        original = self.ask(*cmd, "--save", "early", "--case", "B")
        with redirect_stdout(StringIO()) as output:
            self.ask("questions", "copy", "global/check", "local")
        draft = Path(output.getvalue().strip())
        draft.write_bytes(encode(dict(spec, expected=["no"])))
        revised = self.ask(*cmd, "--draft", "local", "--save", "local")
        declaration.write_bytes(draft.read_bytes())
        draft.unlink()
        review = self.ask("questions", "compare", "early", "local")
        self.assertEqual(review["comparison"]["cleared"], ["B"])
        self.assertEqual(review["comparison"]["sizes"], [2, 2])
        with redirect_stdout(StringIO()) as output:
            cli.show(original)
            cli.show(revised)
            cli.show(review)
        for needle in ("1 unexpected among 1 resolved", "seen true", "private draft local",
                       "Maintained definition", "became expected 1"):
            self.assertIn(needle, output.getvalue())
        self.manifest.write_text(self.config + '[projects.one.inputs.later]\nfixture="later.jsonl"\n'
                                 + f'sha256="{self.h.revision}"\n')
        self.put("projects/one/fixtures/later.jsonl", self.h.export())
        self.ask(*cmd, "--input", "later", "--save", "new")
        delta = self.ask("questions", "compare", "local", "new")["comparison"]
        self.assertTrue(delta["same"]["question"] and delta["same"]["inventory"])
        self.assertFalse(delta["same"]["input"])
        self.assertFalse(delta["details"])
        self.assertTrue(self.ask("questions", "verify", "early", "--pin", original["saved"]["sha256"])["pinned"])
        packet = json.loads(self.ws.answer("early").read_bytes())
        packet["report"]["results"][0]["distribution"][0]["count"] = 1
        self.ws.answer("early").write_bytes(encode(packet) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask("questions", "compare", "early", "local")

    def test_named_inputs_have_independent_selection_pins_and_replay(self):
        other = Ledger()
        other.add("receipt", "file", "trial")
        self.manifest.write_text(self.config + f'[projects.one.inputs.jobs]\nsha256="{other.revision}"\n')
        private = self.ws.root.parent / "receipts.jsonl"
        private.write_bytes(other.export())
        cmd = ("ask", "global/count", "--project", "one")
        missing = self.ask(*cmd, "--input", "jobs")["results"][0]
        self.assertIn("bind one FILE --input jobs", missing["error"])
        self.assertEqual(self.ask(*cmd)["results"][0]["input"], "default")
        with redirect_stdout(StringIO()):
            self.ask("questions", "bind", "one", str(private), "--input", "jobs")
        self.assertEqual(self.ask("questions", "inspect")["inputs"]["one/jobs"]["binding"], "bound")
        report = self.ask("ask", "global/count", "--all", "--input", "jobs")
        self.assertEqual([r["status"] for r in report["results"]], ["ok", "error"])
        self.assertEqual(report["results"][0]["records"], 1)
        self.ask(*cmd, "--input", "jobs", "--save", "named")
        self.assertEqual(self.ask("questions", "verify", "named")["revision"], other.revision)
        private.write_bytes(self.h.export())
        self.assertIn("pin mismatch", self.ask(*cmd, "--input", "jobs")["results"][0]["error"])
        self.assertEqual(self.ask(*cmd)["results"][0]["records"], 3)
        self.ask(*cmd, "--save", "old")
        old = self.ws.answer("old")
        packet = json.loads(old.read_bytes())
        del packet["report"]["results"][0]["input"]
        old.write_bytes(encode(packet) + b"\n")
        self.assertEqual(self.ask("questions", "verify", "old")["revision"], self.h.revision)

    def test_still_unresolved_shows_the_new_conflict_and_its_two_citations_after_replay(self):
        from itl_support import Projection

        p = Projection()
        p.evidence("old", "sheet#1", "X", origin="left")
        p.evidence("new", "sheet#2", "Y", origin="left")
        p.evidence("gap", "sheet#3", gap="unclear", origin="right")
        key = "a case"
        p.case(key, "plan", dict(marks=["old", "new", "gap"]))
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="marks",
                    title="Which mark?", examples=[key], assumptions="No contradictions and two models.",
                    rule={"type": "agreement", "minimum": 2})
        self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision))
        self.put("projects/one/questions/marks.json", encode(spec))
        self.ask("ask", "one/marks", "--without", "new", "--save", "early")
        full = self.ask("ask", "one/marks", "--save", "late")
        self.manifest.unlink()
        options = ("--inventory", str(self.root / "projects/one/fixtures/data.jsonl"))
        compare = ("questions", "compare", "early", "late", "--left-inventory", options[1],
                   "--right-inventory", options[1])
        report = self.ask(*compare)
        self.assertEqual(report["comparison"]["uncertainty"]["unresolved"]["reason_changed"], [key])
        self.assertEqual(cli.focused_upstream(self.ask(*compare, "--upstream"))["comparison"]["uncertainty"],
                         report["comparison"]["uncertainty"])
        focused = self.ask(*compare, "--case", key)
        old, new = focused["answers"]
        self.assertEqual(old["agreement"]["within"], {})
        self.assertNotIn("sheet#2", str(old))
        self.assertEqual(new["agreement"]["within"], {"left": ["old", "new"]})
        verified = self.ask("questions", "verify", "late", *options, "--case", key)
        self.assertEqual(verified["readings"][key]["agreement"], new["agreement"])
        crossed = self.ask(*compare, "--cross", "--case", key)
        self.assertEqual([c["agreement"] for c in crossed["crossed"]["cells"]],
                         [old["agreement"]] * 2 + [new["agreement"]] * 2)
        for item in (report, full, focused, verified, crossed):
            with redirect_stdout(StringIO()) as text:
                cli.show(item)
            if item is report:
                self.assertIn("Reason changed 1 · try --case='a case'", text.getvalue())
                self.assertIn("Conflicts none → within an origin", text.getvalue())
            else:
                self.assertIn('Conflict within "left" · old new', text.getvalue())

    def test_origin_withdrawal_replays_and_compares_the_resolved_ids_at_each_cutoff(self):
        from itl_support import Projection
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="marks",
                    title="Which mark?", examples=["row"], assumptions="One model and no disagreement.",
                    rule={"type": "agreement", "minimum": 1})
        self.put("projects/one/questions/marks.json", encode(spec))
        p = Projection()
        p.evidence("a", "first", False, origin="A")
        p.evidence("b", "second", 0, origin="B")
        p.case("row", "plan", {"marks": ["a", "b", "again"]})
        old = self.put("projects/one/fixtures/early.jsonl", p.ledger.export())
        p.evidence("again", "reread", False, origin="A")
        new = self.put("projects/one/fixtures/data.jsonl", p.ledger.export())
        self.manifest.write_text(self.config.replace(self.h.revision, p.ledger.revision)
                                 + '[projects.one.inputs.early]\nfixture="early.jsonl"\n'
                                 + f'sha256="{pin(old.read_bytes())}"\n')
        cmd = ("ask", "one/marks", "--without-origin")
        first = self.ask(*cmd, "A", "--input", "early", "--save", "first")
        with redirect_stdout(StringIO()) as hint:
            cli.show(first)
        self.assertIn("Cases with gaps apart from withdrawals 1 · row · again · absent", hint.getvalue())
        with self.assertRaisesRegex(ValueError, "save baseline.*Redirected --json"):
            self.ask("questions", "challenge", "output.json", "--template")
        latest = self.ask(*cmd, "A", "--save", "last")
        trial = self.ask("questions", "resume", "first", "--draft", "again")
        self.assertEqual((trial["previous_input"], trial["previous_view"]), ("early", ["without_origin"]))
        again = self.ask("ask", "one/marks", "--draft", "again")["results"][0]
        self.assertEqual(again["input"], "default")
        self.assertFalse(again["view"]["without"])
        self.assertEqual(self.ask("questions", "private")["answers"][0]["options"]["without_origin"],
                         dict(first="A", count=1))
        self.ask(*cmd, "B", "--save", "opposite")
        row = latest["results"][0]
        self.assertEqual(row["arguments"], {"without_origin": ["A"]})
        self.assertEqual(row["origins"]["without_origin"], "invocation")
        self.assertEqual(row["view"]["without"], ["a", "again"])
        trial = self.ask("questions", "challenge", "last", "--case", "row", "--with",
                         str(self.root / "projects/one/questions/marks.json"))
        summary = cli.focused_challenge(trial)["proposal"]
        self.assertEqual(summary["withheld_count"], 2)
        self.assertEqual(summary["view_sha256"], row["view_sha256"])
        self.assertNotIn("view", summary)
        self.assertEqual(trial["proposal"]["view"], row["view"])
        both = self.ask(*cmd, "A", "--without-origin", "B")
        self.assertEqual(both["results"][0]["counts"], {"unresolved": 1})
        report = self.ask("questions", "compare", "first", "last")
        fixed = report["comparison"]["same"]
        self.assertTrue(fixed["without_origin"])
        self.assertFalse(fixed["withdrawal"])
        opposed = self.ask("questions", "compare", "last", "opposite")
        self.assertEqual(opposed["comparison"]["different_values"], ["row"])
        with redirect_stdout(StringIO()) as text:
            for item in (latest, report, opposed):
                cli.show(item)
        for part in ("origin A · 2 evidence records", "Same origins, different ordered list of evidence IDs", "try --case row"):
            self.assertIn(part, text.getvalue())
        self.assertIn("no evidence with origin", self.ask(*cmd, "a")["results"][0]["error"])
        with self.assertRaisesRegex(ValueError, "only support"):
            self.ask("ask", "one/review", "--without-origin", "A")
        packet = self.ws.answer("last")
        self.manifest.unlink()
        verify = ("questions", "verify", "--file", str(packet), "--inventory", str(new), "--pin")
        self.assertTrue(self.ask(*verify, latest["saved"]["sha256"])["pinned"])
        data = json.loads(packet.read_bytes())
        data["report"]["results"][0]["view"]["without"].pop()
        packet.write_bytes(encode(data) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*verify, pin(packet.read_bytes()))

    def test_support_replay_across_adoption_and_later_evidence(self):
        spec = dict(schema="itl-support/v1", operation="support", input="reports", group="approved",
                    title="Can we sign?", examples=["first"], assumptions="Both must sign.", rule={"type": "all"})
        path = self.put("questions/ready.json", encode(spec))
        h = Ledger()
        h.add("a", "evidence", "inbox", facts={"value": True})
        h.add("first", "case", "plan", facts={"groups": {"approved": ["a", "b"]}})
        source = self.put("projects/one/fixtures/reports.jsonl", h.export())

        def select():
            self.manifest.write_text(self.config + f'[projects.one.inputs.reports]\n'
                                     f'fixture="reports.jsonl"\nsha256="{h.revision}"\n')

        select()
        rows = self.ask("ask", "global/ready", "--all")["results"]
        self.assertEqual([x["status"] for x in rows], ["ok", "error"])
        cmd = ("ask", "global/ready", "--project", "one")
        self.ask(*cmd, "--save", "before")
        old = self.ws.root.parent / "old.jsonl"
        old.write_bytes(source.read_bytes())
        h.add("b", "evidence", "inbox", facts={"value": True})
        source.write_bytes(h.export())
        select()
        self.ask(*cmd, "--save", "after")
        self.ask(*cmd, "--save", "restricted", "--without", "b")
        self.manifest.write_text(self.manifest.read_text() + '[projects.one.inputs.original]\n'
                                 f'fixture="old.jsonl"\nsha256="{pin(old.read_bytes())}"\n')
        self.put("projects/one/fixtures/old.jsonl", old.read_bytes())
        self.ask(*cmd, "--input", "original", "--save", "original")
        same = self.ask("questions", "compare", "original", "after")["comparison"]["same"]
        self.assertTrue(same["question"])
        self.assertFalse(same["input"])
        path.unlink()
        with self.assertRaisesRegex(ValueError, "pin changed"):
            self.ask("questions", "verify", "before")
        opened = self.ask("questions", "verify", "before", "--inventory", str(old), "--show")
        self.assertEqual(opened["resolved"], spec)
        with patch.object(cli, "inventory", wraps=cli.inventory) as read:
            delta = self.ask("questions", "compare", "before", "after", "--left-inventory", str(old))["comparison"]
            self.assertEqual(read.call_count, 2)
            lost = self.ask("questions", "compare", "after", "restricted")["comparison"]
            self.assertEqual(read.call_count, 3)  # one inventory behind both answers is read and checked once
        self.assertEqual(delta["gained"], ["first"])
        self.assertFalse(delta["same"]["inventory"])
        self.assertTrue(delta["same"]["question"])
        self.assertEqual(lost["lost"], ["first"])
        self.assertTrue(lost["same"]["inventory"])
        self.assertFalse(lost["same"]["withdrawal"])
        answer = self.ws.answer("restricted")
        packet = json.loads(answer.read_bytes())
        packet["report"]["results"][0]["arguments"] = {}
        answer.write_bytes(encode(packet) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs"):
            self.ask("questions", "compare", "after", "restricted")

    def test_impact_replay_includes_unaffected_readers_and_checks_every_trial(self):
        spec = dict(schema="itl-support/v1", operation="support", input="default",
                    title="Can we sign?", examples=["first"], assumptions="All required.", rule={"type": "all"})
        h = Ledger()
        for key in ("a", "b"):
            h.add(key, "evidence", "inbox#" + key, facts={"value": True})
        h.add("first", "case", "plan", facts={"groups": {"left": ["a"], "right": ["b"]}})
        self.put("projects/one/fixtures/data.jsonl", h.export())
        self.manifest.write_text(self.config.replace(self.h.revision, h.revision))
        for group in ("left", "right"):
            self.put(f"projects/one/questions/{group}.json", encode(dict(spec, group=group)))
            self.ask("ask", "one/" + group, "--withdraw-each", "--save", group)
        cmd = ("questions", "compare", "left", "right")
        result = self.ask(*cmd, "--id", "a")
        self.assertEqual(result["trial"]["source"], "inbox#a")
        first, second = result["trial"]["cases"][0]["readings"]
        self.assertEqual(first["after"]["state"], "incomplete")
        self.assertEqual(second["before"], second["after"])
        with redirect_stdout(StringIO()) as text:
            cli.show(self.ask(*cmd))
            cli.show(result)
        self.assertIn("Lost last answer", text.getvalue())
        self.assertIn("one/right · covered → covered", text.getvalue())
        with self.assertRaisesRegex(ValueError, "no trial"):
            self.ask(*cmd, "--id", "unknown")
        path = self.ws.answer("right")
        packet = json.loads(path.read_bytes())
        packet["report"]["results"][0]["impact"]["trials"].clear()
        path.write_bytes(encode(packet) + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            self.ask(*cmd, "--id", "a")

    def test_replay_labels_the_earlier_handling_of_unattributed_evidence(self):
        spec = dict(schema="itl-support/v1", operation="support", input="default", group="year",
                    title="Print?", examples=["bell"], assumptions="Two originals, no conflict.",
                    rule={"type": "agreement", "minimum": 2})
        self.put("projects/one/questions/print.json", encode(spec))
        h = Ledger()
        h.add("a", "evidence", "ledger", facts={"value": 1905, "origin": "ledger"})
        h.add("b", "evidence", "index", facts={"value": 1905, "origin": "index"})
        h.add("c", "evidence", "note", facts={"value": 1906})
        h.add("bell", "case", "plan", facts={"groups": {"year": ["a", "b", "c"]}})
        self.put("projects/one/fixtures/data.jsonl", h.export())
        self.manifest.write_text(self.config.replace(self.h.revision, h.revision))
        self.ask("ask", "one/print", "--save", "now")
        packet = json.loads(self.ws.answer("now").read_bytes())
        row, = packet["report"]["results"]
        self.assertEqual(row["cases"]["bell"]["reason"], "conflicting observations")
        self.assertEqual(row["support_version"], 2)
        del row["support_version"], row["gap_sources"]
        row.update(cli.calculate(h, spec, {}, legacy_support=True))
        self.assertEqual(row["cases"]["bell"]["value"], 1905)
        cli.write(self.ws.answer("old"), encode(packet) + b"\n")
        self.assertIn("unattributed", self.ask("questions", "verify", "old")["legacy"])
        lookup = self.ask("questions", "where", "c", "--answer", "old")
        self.assertIn("legacy", lookup["answer"]["verified"])
        hit, = lookup["lookup"]["studies"]["one/print"]["matches"]
        self.assertEqual((hit["before"]["value"], hit["gap"]), (1905, "unidentified source"))
        self.assertNotIn("change", hit)
        with self.assertRaisesRegex(ValueError, "legacy support"):
            self.ask("questions", "challenge", "old", "--template")
        with self.assertRaisesRegex(ValueError, "legacy support"):
            self.ask("questions", "resume", "old", "--draft", "trial")
        with self.assertRaisesRegex(ValueError, "current support"):
            self.ask("questions", "recovery", "old")
        diff = self.ask("questions", "compare", "old", "now")["comparison"]
        with self.assertRaisesRegex(ValueError, "legacy support"):
            self.ask("questions", "compare", "old", "now", "--cross")
        self.assertEqual(diff["lost"], ["bell"])
        self.assertTrue(diff["same"]["inventory"])

    def test_private_edit_portable_replay_and_proposed_diff(self):
        cmd = ("ask", "one/review")
        baseline = self.ask(*cmd)
        with redirect_stdout(StringIO()) as output:
            self.ask("questions", "copy", "one/review", "mine")
        draft = Path(output.getvalue().strip())
        self.assertFalse(draft.is_relative_to(self.ws.root))
        self.assertEqual(draft.stat().st_mode & 0o077, 0)
        private = json.loads(draft.read_bytes())
        private["question"]["measure"] = "seen"
        draft.write_bytes(encode(private) + b"\n")
        with redirect_stdout(StringIO()) as output:
            self.ask("questions", "diff", "one/review", "mine", "--as", "proposal")
        self.assertIn("+++ b/.itl/projects/one/questions/proposal.json", output.getvalue())
        self.assertFalse((self.root / "projects/one/questions/proposal.json").exists())
        report = self.ask(*cmd, "--draft", "mine", "--save", "first")
        self.assertEqual(report["results"][0]["origins"], {"measure": "draft"})
        self.assertEqual(report["results"][0]["pairs"][0]["same_ids"], ["B"])
        self.assertEqual(self.ask(*cmd), baseline)
        draft.unlink()
        self.assertEqual(self.ask("questions", "verify", "first")["checks"]["calculation"], "replayed")
        with self.assertRaises(FileExistsError):
            self.ask(*cmd, "--save", "first")
        answer = self.ws.answer("first")
        self.manifest.unlink()
        flags = ("questions", "verify", "--file", str(answer), "--inventory",
                 str(self.root / "projects/one/fixtures/data.jsonl"), "--pin")
        self.assertTrue(self.ask(*flags, report["saved"]["sha256"])["pinned"])
        packet = json.loads(answer.read_bytes())
        packet["report"]["results"][0]["pairs"][0]["same"] = 12
        answer.write_bytes(encode(packet) + b"\n")
        for expected in (report["saved"]["sha256"], pin(answer.read_bytes())):
            with self.assertRaises(ValueError):
                self.ask(*flags, expected)

    def test_received_pattern_compares_with_a_new_measure_after_adoption(self):
        cmd = ("ask", "one/review")
        self.ask(*cmd, "--save", "early")
        packet = json.loads(self.ws.answer("early").read_bytes())
        del packet["report"]["results"][0]["input"]  # before named inputs
        packet["report"]["implementation"] = {"reader": "earlier"}
        file = self.ws.root.parent / "received.json"
        file.write_bytes(encode(packet) + b"\n")
        expected = pin(file.read_bytes())
        inventory = self.root / "projects/one/fixtures/data.jsonl"
        response = self.ask(*cmd, "--measure", "seen", "--save", "new")
        (self.root / "projects/one/questions/review.json").unlink()
        compare = ("questions", "compare")
        supplied = ("--left-file", str(file), "--left-inventory", str(inventory), "--left-pin")
        first = self.ask(*compare, *supplied, expected, "new", "--case", "B")
        self.assertTrue(first["answers"][0]["verified"]["pinned"])
        self.assertTrue(first["answers"][0]["received"])
        self.assertFalse(first["answers"][1]["received"])
        self.assertEqual(first["answers"][0]["sources"], {"z": "test", "a": "test"})
        same = first["comparison"]["same"]
        self.assertEqual({k for k in same if not same[k]}, {"implementation", "measure"})
        self.assertEqual(first["comparison"]["pairs"][0]["became_equal"], ["B"])
        with redirect_stdout(StringIO()) as output:
            cli.show(first)
        for part in ("answer pin matched", "different implementation", "Disagreement → agreement 1 · B", "z z · true"):
            self.assertIn(part, output.getvalue())
        with self.assertRaisesRegex(ValueError, "outside both"):
            self.ask(*compare, *supplied, expected, "new", "--case", "nobody")
        with self.assertRaisesRegex(ValueError, "answer pin mismatch"):
            self.ask(*compare, *supplied, "0" * 64, "new")
        for args in (("--left-file", str(file), "new"), (str(file), "new"), (*supplied, expected, "early", "new")):
            with self.assertRaisesRegex(ValueError, "--left-file"):
                self.ask(*compare, *args)
        new = self.ws.answer("new")
        self.manifest.unlink()
        self.ws.journal = None
        both = (*compare, *supplied, expected, "--right-file", str(new),
                "--right-inventory", str(inventory), "--right-pin", response["saved"]["sha256"])
        self.assertEqual(self.ask(*both)["comparison"], first["comparison"])
        inventory.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            self.ask(*both)

    def test_patterns_switch_inventory_without_changing_the_question_or_silently_falling_back(self):
        early = Ledger()
        early.add("z", "vote", "older", facts=dict(user="B", phase="z", answer="no"))
        self.manifest.write_text(self.config + f'[projects.one.inputs.early]\nfixture="early.jsonl"\nsha256="{early.revision}"\n')
        path = self.put("projects/one/fixtures/early.jsonl", early.export())
        self.put("projects/one/questions/review.json", encode(dict(PAIRS, input="early")))
        cmd = ("ask", "one/review")
        first = self.ask(*cmd, "--save", "first")
        self.assertEqual(first["results"][0]["origins"]["input"], "definition")
        current = self.ask(*cmd, "--input", "default", "--save", "late")
        self.assertEqual(current["results"][0]["origins"]["input"], "invocation")
        delta = self.ask("questions", "compare", "first", "late", "--case", "B")
        self.assertEqual({k for k, v in delta["comparison"]["same"].items() if not v}, {"inventory", "input"})
        self.assertEqual(delta["comparison"]["pairs"][0]["gained"], ["B"])
        self.assertEqual(delta["case"]["before"]["a"], [])
        self.assertEqual(self.ask("questions", "compare", "first", "--left-inventory", str(path), "late",
                                  "--case", "B"), delta)
        path.unlink()
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "error")
        self.assertEqual(self.ask("questions", "verify", "late")["revision"], self.h.revision)

    def test_focused_comparison_names_the_missing_value_and_trace_id(self):
        h = Ledger()
        h.add("record", "vote", "trial", facts=dict(user="B", phase="z"), gaps={"answer": "no valid choice"})
        self.put("projects/one/fixtures/data.jsonl", h.export())
        self.manifest.write_text(self.config.replace(self.h.revision, h.revision))
        result = self.ask("ask", "one/review", "--case", "B")
        with redirect_stdout(StringIO()) as output:
            cli.show(result)
        self.assertIn("z record · no valid choice", output.getvalue())
        self.assertIn("a · missing", output.getvalue())
        self.assertNotIn("choice_view", output.getvalue())

        # A present participant can supply a preview without a whole choice.
        # The ordinary action label is a separate measurement on the same row.
        h = Ledger()
        for case in ("legacy", "title", "prefix", "title-prefix", "unavailable", "complete", "absent"):
            for arm in ("z", "a"):
                if case == "absent" and arm == "a":
                    continue
                facts = dict(user=case, phase=arm, step="stop")
                if case != "legacy":
                    facts["choice_view"] = "complete" if case == "absent" else case
                if case != "unavailable":
                    facts["choice"] = "stop" if case in ("complete", "absent") else "hidden fragment"
                gaps = {"choice": "record unavailable"} if case == "unavailable" else {}
                h.add(case + arm, "vote", "sheet", facts=facts, gaps=gaps)
        self.put("projects/one/fixtures/data.jsonl", h.export())
        self.manifest.write_text(self.config.replace(self.h.revision, h.revision))
        spec = dict(PAIRS, question=dict(PAIRS["question"], measure="choice"),
                    measures=["choice", "step"], examples=[])
        self.put("projects/one/questions/review.json", encode(spec))

        def rendered(*args):
            report = self.ask(*args)
            before = encode(report)
            with redirect_stdout(StringIO()) as out:
                cli.show(report)
            self.assertEqual(encode(report), before)
            self.assertNotIn("hidden fragment", out.getvalue())
            return out.getvalue()

        ask = ("ask", "one/review")
        hint = 'choice_view="complete"'
        self.assertEqual(rendered(*ask, "--save", "original").count(hint), 1)
        for case in ("legacy", "title", "prefix", "title-prefix", "unavailable"):
            text = rendered(*ask, "--case", case)
            self.assertEqual(text.count(hint), 1)
            self.assertIn("dedicated field such as step", text)
        for case in ("complete", "absent"):
            self.assertNotIn(hint, rendered(*ask, "--case", case))
        self.assertNotIn(hint, rendered(*ask, "--measure", "step", "--save", "labels"))
        verify = ("questions", "verify", "original", "--case")
        self.assertEqual(rendered(*verify, "prefix").count(hint), 1)
        self.assertNotIn(hint, rendered(*verify, "absent"))
        self.assertNotIn(hint, rendered("questions", "verify", "labels", "--case", "prefix"))
        compare = ("questions", "compare", "original", "labels", "--case")
        self.assertEqual(rendered(*compare[:-1]).count(hint), 1)
        self.assertEqual(rendered(*compare, "legacy").count(hint), 1)
        self.assertNotIn(hint, rendered(*compare, "absent"))
        for cmd in (verify[:-1], compare[:-1]):
            self.assertEqual(rendered(*cmd, "--case-id", "prefix", "--case-id", "legacy").count(hint), 1)
            self.assertNotIn(hint, rendered(*cmd, "--case-id", "complete", "--case-id", "absent"))

    def test_precedence_and_order_change_identity_without_changing_evidence(self):
        cmd = ("ask", "one/review")
        self.manifest.write_text(self.config + '[defaults]\nmeasure="seen"\n[projects.one.defaults]\nmeasure="answer"')
        self.assertEqual(self.ask(*cmd)["results"][0]["origins"]["measure"], "definition")
        question = dict(PAIRS["question"])
        del question["measure"]
        self.put("projects/one/questions/review.json", encode(dict(PAIRS, question=question)))
        a, = self.ask(*cmd)["results"]
        self.assertEqual(a["origins"]["measure"], "project")
        b, = self.ask(*cmd, "--measure", "seen")["results"]
        self.assertEqual(b["origins"]["measure"], "invocation")
        self.assertNotEqual(a["question_sha256"], b["question_sha256"])
        self.assertEqual(a["revision"], b["revision"])
        question["arms"] = list(reversed(question["arms"]))
        self.put("projects/one/questions/review.json", encode(dict(PAIRS, question=question)))
        c, = self.ask(*cmd)["results"]
        self.assertNotEqual(a["question_sha256"], c["question_sha256"])


if __name__ == "__main__":
    unittest.main()
